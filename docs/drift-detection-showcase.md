# Infrastructure drift detection walkthrough (SI-7 / CM-8(3))

Drift detection combines three existing features: a document that
refreshes from a webhook, a recurring calendar entry, and an Event
Promotion Policy. The [architecture doc](architecture.md#document-repository)
explains how they connect.

This walkthrough runs the whole chain on a live instance: a baseline,
an out-of-band infrastructure change, and the resulting ticket. A
static endpoint stands in for the discovery tool, which keeps the demo
free to run.

## 1. A baseline snapshot as a document

A discovery pipeline, such as Terraform with
[Terracognita](https://github.com/cycloid-community-catalog/terracognita),
publishes its output at an HTTP endpoint. You run that pipeline; RAIN
reads its output. The first snapshot is typed into a plain-text
Document as the baseline:

![The baseline inventory, typed in as a plain-text Document](screenshots/drift-01-baseline-document.png)

## 2. Point the document at the discovery output

On the document's **Auto-update** tab, pick a webhook and turn on
**Emit syslog alert on change**. The webhook is a Generic one under
Admin > Webhooks: the pipeline's URL, method `GET`, and no payload.

![Auto-update tab: webhook picked, syslog alert on change turned on](screenshots/drift-02-auto-update-config.png)

"Refresh from webhook" calls the endpoint and compares the response
with the stored content, line by line. On the first click they match,
so RAIN confirms the baseline: "Refreshed - no change from webhook
response." Every later refresh runs the same comparison.

## 3. Schedule the check

A **Calendar** entry puts the refresh on a schedule: a recurrence, the
monitor document as Related document, and "Also auto-refresh from its
webhook" checked.

![Calendar entry: weekly recurrence, the inventory document related, auto-refresh on](screenshots/drift-03-calendar-entry.png)

The worker's calendar sweep runs hourly. On each day the entry is due,
it runs the same refresh, diff, and alert as the button. The rest of
this walkthrough clicks the button to skip the wait.

## 4. Turn a diff into a ticket

A detected change becomes a syslog event with `host="documents"` and
`program` set to the document's number. An **Event Promotion Policy**
matching `program` against that number turns it into a ticket:

![Event Promotion Policy: match program against this document's own number](screenshots/drift-04-policy.png)

Patterns match anywhere in the field, so anchor them: `^DOC-000009$`
matches exactly one document, while `DOC-000009` would also match
`DOC-0000091`.

## 5. Drift caught automatically

The endpoint now reports a change that skipped change management: a
security group gained an inbound rule opening port 22 to the internet.
The next refresh catches it. RAIN stores the new snapshot, computes the
diff, and sends the alert event through the same promotion step as
network syslog. The policy from step 4 opens a ticket:

![The resulting ticket: the diff and alert, opened automatically](screenshots/drift-05-ticket.png)

The ticket's description is the captured event:

```
Document DOC-000009 (Production AWS Environment Inventory) content changed via webhook refresh

Host: documents
Program: DOC-000009
Severity: notice (5)

Raw:
document #9 webhook refresh (webhook: Cloud Inventory Discovery)

--- 
+++ 
@@ -9,3 +9,3 @@
 Security Groups:
-- sg-0d4e5f6789012345  web-sg  inbound: 443/tcp from 0.0.0.0/0, 22/tcp from 198.51.100.0/24
+- sg-0d4e5f6789012345  web-sg  inbound: 443/tcp from 0.0.0.0/0, 22/tcp from 198.51.100.0/24, 22/tcp from 0.0.0.0/0
 - sg-0e5f678901234567  db-sg   inbound: 5432/tcp from sg-0d4e5f6789012345 only
```

The ticket says "Reported by: Event Promotion Policy: Cloud inventory
drift" and links the source event and the policy. An assessor can trace
the incident straight to the diff that produced it.

## Controls this supports

- **SI-7** (Software, Firmware, and Information Integrity) and
  **CM-8(3)** (Automated Unauthorized Component Detection): scheduled
  discovery, diffed against the last snapshot, with an automatic alert
  on change.
- With **CM-2** (the baseline snapshot) and **CM-3** (approved change
  tickets), it shows that every change was approved and that nothing
  else changed. See the [ITSM controls mapping](itsm-controls-mapping.md).

## Starter template

[`cloud-environment-register.rain`](compliance-templates/bundles/cloud-environment-register.rain)
adds a Cloud Environment asset type for recording which account or
environment each monitor covers.

## Scope

This catches undocumented changes, the gap that a baseline and an
approval trail leave open. Your pipeline does the discovery; RAIN
stores its text output, diffs it, and alerts. A person decides whether
a diff is a problem.

Checks run on the calendar's schedule, swept hourly. Each monitored
environment uses one document, one webhook, one calendar entry, and
one policy, so ten accounts means ten sets.

## Try it yourself

1. Run a discovery tool on a schedule and publish its output over
   HTTP.
2. **Documents > New document**, "Type new content" tab: enter the
   first snapshot.
3. On the document's **Auto-update** tab, pick a Generic webhook for
   the discovery endpoint and check "Emit syslog alert on change".
4. **Calendar > New entry**: set a recurrence, relate the document,
   and check "Also auto-refresh from its webhook".
5. **Records Authority > Event Promotion Policies**: match `program`
   against `^<document number>$`.
6. Wait for the scheduled refresh, or click "Refresh from webhook". A
   change posts the alert and opens the ticket.
