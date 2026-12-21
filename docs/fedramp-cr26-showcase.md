# FedRAMP CR26 in RAIN

FedRAMP's **Consolidated Rules for 2026 (CR26)**, published June 24,
2026, merge the 20x pilot's rules into one ruleset that covers keeping
a certification as well as earning it. They apply to 20x Class B
certifications. Adoption became optional on July 4, 2026, and a
certified provider must follow CR26 by its first independent
assessment starting on or after January 1, 2027.

This walkthrough covers four CR26 review areas against a live RAIN
instance:

1. [Significant Change Notifications](#1-significant-change-notifications),
   worked through to a real exported file.
2. [Inventory and SBOM](#2-inventory-and-sbom).
3. [Cryptographic modules](#3-cryptographic-modules).
4. [Collaborative Continuous Monitoring](#4-collaborative-continuous-monitoring).

Other CR26 areas use features covered elsewhere: vulnerability
tickets and the VER exports, POA&M and Ongoing Certification Report
fields, incident reporting, and the Certification Package templates.
See the [compliance templates guide](compliance-templates/README.md#produce-fedramp-submissions)
and the [ITSM controls mapping](itsm-controls-mapping.md).

The rule details below come from FedRAMP's published text, for example
[the SCN rule](https://www.fedramp.gov/2026/reference/20x/b/significant-change-notification/).
If FedRAMP revises a rule, its page is the source of truth.

## 1. Significant Change Notifications

### What changed

CR26 replaces the Significant Change *Request* process (ask, wait for
approval, then change) with a Significant Change *Notification*
process: evaluate the change, then notify. Only the most disruptive
category still works like a request. The blanket "30 days notice for
any significant change" rule is gone. The provider puts each change in
one of three categories (rule SCN-CSO-EVA), and the category sets the
timing:

| Category | Covers | Notification |
|---|---|---|
| **Routine Recurring** | Day-to-day operations: patching, signature updates, capacity, firewall rule changes. No major availability impact, no executive approval. | None (rule SCN-RTR-NNR) |
| **Adaptive** | Irregular but contained: an OS upgrade with breaking changes, a multi-week rollout, a crypto module swap. Needs planning and verification, with small changes to security plans. | One notice within 10 business days **after** completion |
| **Transformative** | Rare changes to the service's risk profile: a new third-party service, a new management plane, a datacenter move, a new AI capability touching customer data. | Notices 30 business days **before** starting, 10 days before, within 5 days after completion, and within 5 days after independent verification |

Every notification carries the same fields (rule SCN-CSO-INF): the
certification package, the change type and why, a description, the
reason, customer impact, a plan and timeline with milestones, the
affected controls or Key Security Indicators, and an impact analysis.
[`fedramp-scn-fields.rain`](compliance-templates/bundles/fedramp-scn-fields.rain)
adds exactly these fields to RAIN's change tickets.

### The worked example

A provider changes its signing-key rotation. The scope is narrow, with
no new components, but it goes beyond routine patching, so it's
**Adaptive**. In RAIN it's an ordinary change ticket:

![A change ticket with its SCN fields, pending CAB approval](screenshots/scn-01-change-ticket.png)

`CHG-000001` goes through the tenant's normal approval flow (CAB
sign-off, still pending here). The SCN fields sit next to the built-in
ones: change type `Adaptive`, the reasoning, a plan and timeline, three
dated milestones, and the two controls the procedure touches, SC-12 and
SC-13. The workflow is the same as any other change; the ticket just
has eleven more fields.

The export used Records Authority > Export with type change, format
JSON, and `fedramp-scn-export.jq` attached (with the certification
package URL set once at the top of the file). A second, mostly blank
change ticket (`CHG-000002`) was included to show that an incomplete
ticket doesn't break the batch. This is the downloaded file, unedited:

```json
[
  {
    "changeDescription": "Bump base image",
    "certificationPackageOverviewUri": "https://acme-corp.example.com/fedramp/certification-package-overview"
  },
  {
    "changeDescription": "Rotated the API signing key pair ahead of scheduled expiry.",
    "certificationPackageOverviewUri": "https://acme-corp.example.com/fedramp/certification-package-overview",
    "changeType": "Adaptive",
    "changeTypeExplanation": "No new components or trust boundaries introduced.",
    "reason": "Scheduled key rotation per policy.",
    "customerImpact": "No customer-visible downtime expected.",
    "assessorName": "Acme 3PAO",
    "impactAnalysis": "Low risk, reversible change.",
    "impactedControls": ["SC-12", "SC-13"],
    "planAndTimeline": {
      "summary": "Keys rotated during a maintenance window with rollback plan.",
      "plannedStart": "2026-09-10",
      "plannedCompletion": "2026-09-12",
      "milestones": [
        { "milestoneDescription": "Generate new keys", "targetDate": "2026-09-10" },
        { "milestoneDescription": "Cutover", "targetDate": "2026-09-11" },
        { "milestoneDescription": "Revoke old keys", "targetDate": "2026-09-12" }
      ]
    }
  }
]
```

The certification package URL is a constant, so it appears on every
object. The first object is the blank ticket: it still exports, with
the optional fields left out. Both objects were checked against
FedRAMP's published schema with the `jsonschema` library, using the
schema fetched live from fedramp.gov. The blank ticket fails with
`'changeType' is a required property`, which is correct for a change
nobody has categorized yet. The completed ticket passes.

## 2. Inventory and SBOM

[`software-inventory-register.rain`](compliance-templates/bundles/software-inventory-register.rain)
creates a **Software Component** asset type, with one row per
application, library, container image, OS package, or dependency in
scope:

![A Software Component: OpenSSL, with version, source, license, and scope](screenshots/cr26-01-sbom-component.png)

Each row records the component type, version, vendor or source,
repository, digest (for container images), license, whether it's
inside the authorization boundary, when it was last reviewed, known
vulnerabilities, and what depends on it. The separate
`software-license-register.rain` tracks purchases and renewals; this
register tracks what's actually running.

## 3. Cryptographic modules

[`encryption-key-cert-register.rain`](compliance-templates/bundles/encryption-key-cert-register.rain)
tracks keys and certificates: algorithm, issuer, rotation owner,
expiration, and status. Three fields cover CR26's cryptographic module
review:

![An Encryption Key / Certificate row with FIPS validation status, certificate number, and module name](screenshots/cr26-02-crypto-module.png)

- **FIPS validation status**: a list, because a module can be
  validated under FIPS 140-2 or 140-3, be pending, or not apply.
- **FIPS certificate number**.
- **Crypto module / library**: the implementation that does the work,
  such as "OpenSSL 3.0 FIPS Provider". The algorithm alone (RSA-2048)
  doesn't say which validated module performed it.

If you imported this bundle before these fields existed, import it
again. That adds the new fields and leaves existing rows alone.

## 4. Collaborative Continuous Monitoring

[`conmon-submission-register.rain`](compliance-templates/bundles/conmon-submission-register.rain)
creates a **ConMon Submission** asset type, with one row per monthly
package delivered to FedRAMP and authorized agencies:

![A ConMon Submission for 2026-09, with scan and POA&M summaries, finding counts, and recipients](screenshots/cr26-03-conmon-submission.png)

Each row records the submission date, a scan summary, a POA&M summary,
new and closed finding counts, any deviation requests, who received it,
where the evidence lives, whether it was acknowledged, and a status
(Draft, Submitted, Acknowledged, or Late).

To get a monthly reminder, use the same pattern as the
[drift detection walkthrough](drift-detection-showcase.md): a monthly
calendar entry with "Emit syslog event on occurrence" on, and an Event
Promotion Policy matching that event's program to open a ticket. To
share the package, publish it as a Trust Center document and link it
from the submission row.

## What RAIN does and doesn't do here

**RAIN provides:**

- A register for every change, since the tickets already exist.
- The SCN fields, and an export that matches FedRAMP's schema.
- An approval trail, using the existing change approval flows.
- Registers for software components, crypto modules, and ConMon
  deliveries, each a quick import.

**You still:**

- Categorize each change. SCN-CSO-EVA makes that the provider's
  judgment; RAIN records it in the change type field.
- Track notification deadlines. RAIN doesn't enforce them, though a
  due date or calendar entry can remind you.
- Submit notifications and ConMon packages to FedRAMP and agencies
  (SCN-CSO-NOM). The exports feed that process.
- Generate the SBOM with your own tool, such as syft or trivy. RAIN
  stores the results.
- Look up FIPS certificates in NIST's CMVP database. RAIN stores the
  number you enter, without checking it.
- Produce the scan and POA&M summaries for each ConMon package, from
  scanner imports, POA&M fields, or elsewhere.

## Reproducing this

1. Admin > Config Bundles > Tenant > Import:
   `fedramp-scn-fields.rain`, `software-inventory-register.rain`,
   `encryption-key-cert-register.rain`, and
   `conmon-submission-register.rain` from
   [`compliance-templates/bundles/`](compliance-templates/bundles/).
2. For the SCN: Records Authority > New ticket, type Change. Fill in
   the SCN fields with the usual title, description, and approval flow.
3. Set `certification_package_overview_uri` at the top of
   `compliance-templates/transforms/fedramp-scn-export.jq`. Then go to
   Records Authority > Export, choose type change and format JSON, and
   attach the edited file under "JSON transform (optional)".
4. For the registers: Assets > New asset. Pick the new asset type and
   add one row per component, crypto module, or monthly submission.
5. Optionally, for ConMon reminders: Calendar > New entry with a
   monthly repeat and "Emit syslog event on occurrence" on, then an
   Event Promotion Policy matching that event's program.
