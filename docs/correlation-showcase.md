# Event correlation walkthrough

**Event Promotion Policies** (Records Authority > Event Promotion
Policies) decide what happens to each incoming syslog event: open a
ticket, fold into a ticket that's already open, or stay in the event
feed. There are three promotion types:

- **Single event**: every match opens a ticket.
- **Repetition**: matches with the same computed title fold into one
  open ticket.
- **ML anomaly**: scores each match against a learned baseline and
  opens a ticket for outliers.

Single event and Repetition policies run in order, and the first match
wins, so an event opens at most one ticket that way. Every active ML
anomaly policy also scores the event on its own.

This walkthrough runs Repetition and ML anomaly policies against events
sent to a live instance. The code lives in `rain.modules.tickets.rules`;
the [architecture doc](architecture.md#event-promotion-policies) covers
the design.

## 1. Repetition: one ticket for many repeats

A Repetition policy builds a title from the event, here
`Repeated failed SSH logins on {host}`. The first match opens a ticket.
Each later match that builds the same title, while that ticket is still
open, folds into it: the ticket counts it under Repeats, and adds a
"Repeat occurrence" comment for the first one and then at most one
summary comment every 15 minutes. The ticket is flagged
**Problematic** so it stands out in every list.

![Event Promotion Policies list](screenshots/correlation-01-policies.png)

The list shows all three types: a Single event policy, this Repetition
policy, and the ML anomaly policy from part 2, already **LIVE** after
its warm-up.

![Repetition policy configuration](screenshots/correlation-02-repetition-config.png)

The policy matches `message` against `authentication failure`.
"Also flag statistically unusual occurrences" is on (the default for
new policies). It runs an anomaly model over this policy's events,
using severity, message length, and time of day, so one unusual repeat
still stands out. Its training table shows 4 of the 250 events it needs
for a baseline.

Four `sudo` PAM failures went to the syslog listener
(`nc localhost 5514`, RFC 3164 framing), all from `web-prod-03`:

```
<86>Sep 23 09:51:54 web-prod-03 sudo[4821]: pam_unix(sudo:auth): authentication failure; ...
<86>Sep 23 09:51:55 web-prod-03 sudo[4833]: pam_unix(sudo:auth): authentication failure; ...
<86>Sep 23 09:51:56 web-prod-03 sudo[4841]: pam_unix(sudo:auth): authentication failure; ...
<86>Sep 23 09:51:57 web-prod-03 sudo[4855]: pam_unix(sudo:auth): authentication failure; ...
```

The first opened `INC-000002`, and the other three folded into it:

![Resulting Problematic ticket](screenshots/correlation-04-repetition-ticket.png)

The ticket shows `HIGH PRIORITY`, `PROBLEMATIC`, and `INCIDENT`, with
"Reported by: Event Promotion Policy: Repeated SSH login failures". The
activity feed shows the repeats with each quoted event's parsed fields
and raw line. Four events, one ticket, full history.

## 2. ML anomaly: scoring against a learned baseline

An ML anomaly policy learns what's typical for its events (severity,
message length, time of day). It scores each new event from 0 to 1,
where higher means more unusual, and fires when the score clears the
threshold. It starts scoring after a warm-up count, so a new policy's
first events build the baseline.

![ML anomaly policy configuration](screenshots/correlation-03-ml-config.png)

This policy matches `message` against `ALLOW OUT`, a firewall
allow-rule line, and keeps a separate model per `host`. It uses Local
Outlier Factor, which suits small samples like this demo, with a
warm-up of 10 events and the default 0.7 threshold.

Ten routine lines came first, all from `fw-edge-01`, with the same
severity and similar length:

```
<134>Sep 23 ... fw-edge-01 pf[300]: ALLOW OUT tcp 10.0.1.15:51000 -> 93.184.216.34:443
<134>Sep 23 ... fw-edge-01 pf[300]: ALLOW OUT tcp 10.0.1.15:51001 -> 93.184.216.34:443
... (8 more, same shape)
```

Then one line with higher severity, a much longer message, and
suspicious content:

```
<130>Sep 23 ... fw-edge-01 pf[300]: ALLOW OUT tcp 10.0.1.15:59999 -> 185.220.101.7:4444 SUSPICIOUS-LARGE-TRANSFER bytes=48302119 flagged-by-threat-intel=true tor-exit-node=true country=RU asn=AS12297
```

The ten baseline lines trained the model. The eleventh scored 1.0 and
fired:

![Resulting ML anomaly ticket](screenshots/correlation-05-ml-ticket.png)

The description records the reason: "Anomaly score 1.000 (threshold
0.7) on a Local Outlier Factor model trained over 10+ prior events
(grouped by host = fw-edge-01)", followed by the event's full text. An
assessor or an on-call engineer can check the score against its input.

## 3. Combining policies to cut ticket volume

In practice a tenant runs several policies together, ordered by
`sort_order`. The goal is a short queue of tickets worth a person's
time drawn from a much larger event feed. Each type plays a part:

- **Repetition absorbs the bulk.** A noisy source can send hundreds of
  matching lines a day. One Repetition policy per known-noisy pattern
  turns them into one ticket per host with a comment per repeat.
- **ML anomaly fires on outliers.** Routine traffic trains the model,
  and only events that clear `ml_score_threshold` after
  `ml_warmup_count` open tickets. In part 2, ten routine events trained
  the model and the eleventh fired.
- **Single event covers what matters every time.** Use it for narrow,
  serious signatures where each occurrence deserves its own record.
- **Unmatched events stay in the feed.** They're searchable in Events
  and open no tickets.

**Per-policy settings:**

| Setting | Applies to | What it does |
|---|---|---|
| `match_field` / `pattern` | all | Which events the policy evaluates. |
| `sort_order` | single, repetition | Order of the first-match-wins pass. |
| `title_template` | single, repetition | Defines "the same" for folding: events that build the same title fold into the same open ticket. |
| `ml_sidecar_enabled` | repetition | Adds anomaly scoring to a Repetition policy's own events. |
| `group_by` (none / host / program) | ml_anomaly | One model per value, so each host or program has its own baseline. |
| `ml_algorithm` | ml_anomaly | Half-Space Trees (default; fast and light, best at spikes), Local Outlier Factor (density-based, useful sooner on small samples), or One-Class SVM (best when normal traffic is stable). |
| `ml_warmup_count` | ml_anomaly | Events a model sees before it can fire. |
| `ml_score_threshold` | ml_anomaly | The score, from 0 to 1, an event must clear to fire. |
| `window_minutes` | ml_anomaly | Cooldown after a fire, per group. |

**Layering.** Put narrow Repetition policies for the loudest patterns
first, and a broad Single event policy last to catch anything new. ML
anomaly policies sit outside that order and score every matching event
alongside it. Together they fold known noise, catch new patterns, and
flag outliers.

**After a ticket exists**, **Platform Response Rules** take over. They
react to ticket events (created, closed, change approved) for tickets
from policies and people alike, and every matching rule fires. Actions
include Slack and email notifications, webhooks, the **Invoke Chat
Completions API** action (see the [AI triage walkthrough](ai-triage-showcase.md)),
attaching documents or assets, marking a ticket problematic, root
cause analysis, and adding watchers.

## Try it yourself

1. Admin > Syslog Listener: add a routing rule (`host` matches `.*`)
   pointing at your tenant.
2. Records Authority > Event Promotion Policies > New policy: build
   the two policies above, or your own.
3. Send RFC 3164 lines to the syslog port (`5514` by default, TCP or
   UDP, one per line): `printf '<86>...\n' | nc localhost 5514`.
4. Watch Records Authority > Events (live), or open the ticket once a
   policy fires.
