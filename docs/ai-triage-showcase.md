# AI triage walkthrough

A Chat Completions API webhook and the **Invoke Chat Completions API**
rule action let any OpenAI-compatible provider triage a ticket the
moment it's created. That includes OpenAI, Gemini's compatibility
endpoint, and self-hosted models that speak the same API.

This walkthrough runs Level 0 triage of a security alert against a SOC
playbook on a live instance. A small mock server plays the provider, so
the run costs nothing. The webhook, the rule, the HTTP request, and the
posted comment are the same as with a paid provider.

## 1. The playbook document

A Level 0 analyst checks an alert against the team's playbook:
escalation thresholds, known-good IP ranges, and who gets paged. In
RAIN that playbook is an ordinary Document, typed in directly.

![The Security Operations Playbook, a plain-text Document](screenshots/ai-triage-01-playbook-document.png)

It becomes shared context because a webhook points at it in the next
step.

## 2. The Chat Completions webhook

Admin > Webhooks > New webhook, kind **Chat Completions API**:

![Webhook configuration: model, custom prompt, and the playbook picked as shared memory](screenshots/ai-triage-02-webhook-config.png)

- **URL**: the provider's Chat Completions endpoint, such as
  `https://api.openai.com/v1/chat/completions`.
- **Headers**: the API key, as `Authorization: Bearer ...`.
- **Model**: the model name.
- **Custom prompt**: for example, "You are a Level 0 SOC triage
  analyst...".
- **Shared project memory**: the playbook document.

At call time the custom prompt and the playbook's full text are joined
into one system message, so the model sees both on every call.

## 3. The Platform Response Rule

Records Authority > Platform Response Rules: a rule on **When an
incident is created**, matching titles such as
`(?i)failed login|brute.force|unauthorized access`, with one action:

![The rule's action flow: one step, Invoke Chat Completions API](screenshots/ai-triage-03-rule-flow.png)

The action's picker lists this tenant's webhooks with their kind, for
example `SOC L0 Triage Assistant (Chat Completions API)`. Saving the
action with a generic webhook is refused with an explanation.

## 4. An alert triaged on arrival

An incident ticket shaped like a SIEM alert. In production it would
arrive through the syslog listener and an Event Promotion Policy.

> **14 failed login attempts for admin@acme.com from 203.0.113.45**
> SIEM alert: 14 failed authentication attempts against
> admin@acme.com in a 2-minute window, all from source IP
> 203.0.113.45. No successful login recorded for this account in the
> same window.

The rule fired on creation:

![The resulting ticket: the AI's triage comment as the first activity entry](screenshots/ai-triage-04-ticket-result.png)

The comment is the first entry after the rule's own log line, ahead of
any human action. It compares the numbers with the playbook's
thresholds (14 attempts against the 5-in-5-minutes bar, the source IP
against the known-good ranges), classifies the alert, and recommends a
next step with its reasoning.

The request RAIN sent, as captured by the mock provider:

```json
{
  "model": "gpt-4o-mini-mock",
  "messages": [
    {
      "role": "system",
      "content": "You are a Level 0 SOC triage analyst. Classify the alert, check it against the shared playbook's thresholds, and give a clear escalate/close recommendation.\n\nAcme Corp Security Operations Playbook (L0 Triage)\n\nEscalation thresholds:\n- Brute force: 5+ failed authentication attempts ...(the full playbook text)..."
    },
    {
      "role": "user",
      "content": "Ticket: INC-000005\nType: incident\nTitle: 14 failed login attempts for admin@acme.com from 203.0.113.45\nSeverity: medium\nStatus: open\n\nDescription:\nSIEM alert: 14 failed authentication attempts against admin@acme.com in a 2-minute window, all from source IP 203.0.113.45. No successful login recorded for this account in the same window."
    }
  ]
}
```

The system message holds the prompt followed by the playbook. The user
message holds the ticket's fields, built by
`rain.modules.webhooks.service._ticket_payload_text` for every
provider.

## Scope

This covers Level 0 triage: a classification and a recommended action
within seconds, applied from the same written playbook every time, so
whoever picks up the ticket starts from a documented first pass.

Taking action stays with people or with other automation. Disabling an
account, blocking an address, or paging on-call each need their own
rule action or a human. The model knows what's in the ticket and the
playbook; to give it more, such as threat intelligence or account
history, add that to the playbook or the payload. Treat its comment as
a first pass that a person confirms.

## Try it yourself

1. Write your team's triage playbook as a Document. Plain text or
   Markdown works best.
2. Admin > Webhooks > New webhook, kind Chat Completions API. Enter
   the provider endpoint, the API key in Headers, a model, a custom
   prompt, and the playbook as shared memory.
3. Records Authority > Platform Response Rules > New rule. Pick
   "When an incident is created" (or vulnerability or change), add a
   title pattern, then add the "Invoke Chat Completions API" action
   with your webhook.
4. Create a matching ticket, or let syslog promote one. The triage
   comment appears within a few seconds.
