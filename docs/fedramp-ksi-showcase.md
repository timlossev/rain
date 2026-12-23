# FedRAMP 20x KSI walkthrough: a Security Decision Record

FedRAMP 20x asks a cloud service provider to show, for each of the 46
published Key Security Indicators (KSIs), what is implemented and how
it's validated, as structured evidence. This walkthrough does that in
RAIN on a live instance: it answers indicators, exports a Security
Decision Record, validates it against FedRAMP's schema, and publishes
it to a Trust Center that anyone can read while signed out. Every JSON
block is captured output.

The bundles and transforms are described in
[compliance templates](compliance-templates/README.md#fedramp-20x-key-security-indicators).

## 1. Seed the register

[`fedramp-ksi-starter-kit.rain`](compliance-templates/bundles/fedramp-ksi-starter-kit.rain)
adds a Key Security Indicator asset type, a Security Control asset
type, two export profiles, and the recipe that combines them.
[`fedramp-20x-key-security-indicators.csv`](compliance-templates/data/fedramp-20x-key-security-indicators.csv)
holds FedRAMP's 46 published indicators across 10 families. After
import, `Control Question` holds each requirement's published text and
`Related Controls` its NIST SP 800-53 references.

## 2. Answer a few indicators

Three indicators from three families show the range of answers.

**KSI-CNA-DFP** (Cloud Native Architecture: "The functionality and
privileges for infrastructure and services are strictly defined."),
**Implemented**:

- Narrative: *"Each workload runs under an IAM role scoped to only
  the AWS actions it needs; least-privilege policies are reviewed
  quarterly and enforced by SCPs that block broader grants at the org
  level."*
- Tests: a quarterly least-privilege policy review and a daily
  automated AWS Config conformance scan.
- Evidence: a Report, "AWS Config conformance pack results export,
  Q4 2026", with a location URL on the Trust Center.

**KSI-IAM-AAM** (Identity and Access Management: "The lifecycle and
privileges of all accounts, roles, and groups are securely managed
using automation."), **Partially Implemented**:

- Narrative: *"Human user account provisioning and deprovisioning is
  automated through the identity provider on hire/termination.
  Service account and role lifecycle management is still a manual
  ticket-driven process pending the Q1 2027 automation rollout."*
- A partial answer exports like any other, which keeps the gap visible
  and trackable.

**KSI-MLA-RVL** (Monitoring, Logging, and Auditing: "Logs are
persistently reviewed and audited."), **Not Implemented**:

- Narrative: logs are retained and searchable, and reviewed during
  investigations.
- Assessment: *"Internal review, 2026-10-14: no recurring review in
  place; tracked as finding VULN-00042."*

An unimplemented KSI is a finding. File it as a Vulnerability ticket and
link it to the indicator, as the Assessment field does here. The
"Tracking assessments" section of the compliance templates README
describes the same pattern for control rows.

The other 43 indicators are left blank, as after a fresh import.

## 3. Run the Export Recipe

The starter kit includes the recipe, with two steps (`controls` and
`ksis`), each over its own export profile. After import, attach the
filters as Documents:

| Where | Filter |
|---|---|
| `controls` step | `fedramp-security-decision-record-export.jq`, with its `certification_package_overview_uri`, `metadata_version`, and `metadata_update_source` constants set once |
| `ksis` step | `fedramp-ksi-export.jq` |
| Assembly | `fedramp-ksi-sdr-assembly.jq` |

Set the destination to "Save to a Document" with Trust Center on.

The run covered the 791-row FedRAMP Rev 5 High register from the
[OSCAL SSP walkthrough](oscal-ssp-showcase.md) and the 46-row KSI
register, and produced a 44 KB document. The three answered indicators,
as exported:

```json
{
  "ksiId": "KSI-CNA-DFP",
  "ksiImplementationStatus": "Implemented",
  "ksiImplementation": [
    "Each workload runs under an IAM role scoped to only the AWS actions it needs; least-privilege policies are reviewed quarterly and enforced by SCPs that block broader grants at the org level."
  ],
  "ksiValidation": [
    "AWS Config conformance pack flags any IAM policy exceeding its workload baseline; findings route to a Vulnerability ticket."
  ],
  "ksiAssessment": [
    "Internal review, 2026-10-14: all 42 production roles conform to their workload baseline, zero exceptions open."
  ],
  "ksiTests": [
    "Quarterly least-privilege policy review",
    "Automated AWS Config conformance scan (daily)"
  ],
  "ksiEvidence": [
    {
      "evidenceType": "Report",
      "evidenceDescription": "AWS Config conformance pack results export, Q4 2026",
      "evidenceLocation": "https://trust.acme.example/evidence/cna-dfp-conformance-q4-2026"
    }
  ]
},
{
  "ksiId": "KSI-IAM-AAM",
  "ksiImplementationStatus": "Partially Implemented",
  "ksiImplementation": [
    "Human user account provisioning and deprovisioning is automated through the identity provider on hire/termination. Service account and role lifecycle management is still a manual ticket-driven process pending the Q1 2027 automation rollout."
  ],
  "ksiValidation": [
    "Identity provider SCIM sync logs confirm human accounts; service-account review is a manual quarterly audit today."
  ],
  "ksiAssessment": [
    "Internal review, 2026-10-02: 100% of human accounts automated, service accounts not yet automated."
  ],
  "ksiTests": [
    "Quarterly manual service-account audit"
  ],
  "ksiEvidence": [
    {
      "evidenceType": "Audit Record",
      "evidenceDescription": "Q3 2026 manual service-account review minutes"
    }
  ]
},
{
  "ksiId": "KSI-MLA-RVL",
  "ksiImplementationStatus": "Not Implemented",
  "ksiImplementation": [
    "Logs are currently retained and searchable, but there is no standing review cadence -- logs are only pulled on an as-needed basis during an active investigation."
  ],
  "ksiValidation": [],
  "ksiAssessment": [
    "Internal review, 2026-10-14: no recurring review in place; tracked as finding VULN-00042."
  ],
  "ksiTests": [],
  "ksiEvidence": []
}
```

A blank indicator exports with empty arrays:

```json
{
  "ksiId": "KSI-CED-RAT",
  "ksiImplementation": [],
  "ksiValidation": [],
  "ksiAssessment": [],
  "ksiTests": [],
  "ksiEvidence": []
}
```

Notes on the output:

- `ksiTests` splits the semicolon-separated field into an array.
- `ksiEvidence` appears where an evidence field is filled in.
- `ksiImplementationStatus` appears once a status is set.
- `securityControls` carries all 791 control rows from
  `fedramp-security-decision-record-export.jq`.

## 4. Validate

The document was checked with the `jsonschema` library against
FedRAMP's `fedramp-security-decision-record-schema-2026-06-24.json`,
with its reference to
`fedramp-common-definitions-schema-2026-06-24.json` resolved locally:

```
0 errors
```

All 791 security controls and all 46 KSIs validate as one Security
Decision Record.

## 5. Publish to the Trust Center

With Trust Center on, each recipe run publishes the document on the
tenant's portal. Fetched with no session:

```
$ curl -s http://localhost:8000/portal/acme | grep -o 'FedRAMP Security Decision Record[^<]*'
FedRAMP Security Decision Record (Acme)
```

The listing links to a preview
(`/portal/acme/shared-documents/DOC-000018/preview`) and a download
(`/download`). The download, still signed out, returns the validated
document:

```
$ curl -s http://localhost:8000/portal/acme/shared-documents/DOC-000018/download
{"securityControls": [...791 entries...], "keySecurityIndicators": [...46 entries...], ...}
```

One recipe run takes you from answered indicators to a FedRAMP-shaped
document at a public URL that an agency reviewer can open.

## Scope

RAIN provides the 46-indicator register from FedRAMP's published data,
structured evidence per indicator, the merge into one schema-valid
Security Decision Record, and publishing. Your team decides what
"Implemented" means in your environment and does the control work; RAIN
records the answer and its evidence.

For indicators that call for persistent review, such as KSI-MLA-RVL, a
recurring Calendar entry makes a good re-validation reminder, the same
pattern the [drift detection walkthrough](drift-detection-showcase.md)
uses for its weekly check.
