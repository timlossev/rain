# RAIN

**RAIN** (Response to Asynchronous Interactions in Networks) is a
self-hosted IT system of record: tickets, an asset inventory (CMDB), and
a document repository in one app. It runs entirely on infrastructure you
control, with no outbound calls, telemetry, or license server, so it
fits air-gapped networks and controlled or classified enclaves.

![RAIN screenshot](rain-screenshot.png)

More screens are in [`docs/screenshots/`](docs/screenshots/).

## Why RAIN

Auditors ask for evidence that a control works. A policy document alone
won't do. They want a change ticket that shows who approved what and
when, an incident record with a full timeline, a CMDB entry that proves
an asset was tracked. RAIN produces those records as a side effect of
normal IT work.

- **Self-contained.** `docker compose up` starts the whole stack.
- **Bring your own detection.** Point your existing monitoring, SIEM,
  or EDR at RAIN's built-in syslog listener. It reads plain text, CEF,
  JSON, and key=value messages with no per-source setup.
- **Configurable without code.** Custom asset types, ticket fields, and
  export formats are all set up in the Admin console.
- **Multi-tenant.** Each tenant gets its own Postgres schema.

## Quickstart

You need Docker and Docker Compose.

```sh
python bootstrap.py      # or bootstrap.ps1 / bootstrap.sh
docker compose up --build
```

`bootstrap` writes a `.env` file with random secrets and asks a few
deployment questions. Press Enter to accept the defaults. It runs only
once and never overwrites an existing `.env`.

Open `https://localhost`. Caddy issues a certificate automatically. The
first visit starts a setup wizard that asks for an instance name,
branding, your first tenant, and the first admin account. The wizard
also asks for a one-time setup token, which the app prints to its log:

```bash
docker compose logs app | grep setup
```

To start receiving events, point a syslog-ng destination at this host
on port `5514` (TCP or UDP). The
[ticketing section of the architecture doc](docs/architecture.md#ticketing)
has a ready-to-use snippet.

**Other deployment options**

| Need | Where to look |
|---|---|
| External or managed Postgres, S3 document storage | Comments in `.env.example`, or rerun `bootstrap` |
| One container instead of separate app and worker (`EMBED_WORKER=true`) | `docker-compose.minimal.yml` |
| Kubernetes | [`charts/rain/README.md`](charts/rain/README.md) |

## What it does

**Tickets**
- Incident, vulnerability, and change tickets share one record format.
- Multi-step change approvals, assigned to a group or a person.
- List and Kanban views with the same filters. Kanban groups by status
  or by assignee workload.
- Root cause hints from repeat patterns and similar past tickets.
- Service Catalog forms that create tickets when submitted.
- A public client portal for reporting incidents and making requests.

**Events and automation**
- A built-in syslog listener (UDP, TCP, and TLS per RFC 5425, with
  optional client certificates) and a live event feed.
- Event Promotion Policies turn events into tickets. A policy can fire
  on a single event, fold repeats into one ticket, or flag anomalies
  with unsupervised ML.
- Platform Response Rules react to ticket and document events. Actions
  include Slack, email, and webhook notifications, AI triage through any
  Chat Completions API, and attaching related documents or assets.

**Assets and documents**
- Define your own asset types and fields.
- A document repository with tags, owners, review dates, and tracked
  read acknowledgments.
- Documents can refresh themselves from a webhook.
- Mark documents as shareable to publish them on a public Trust Center
  page.

**Import, export, and reporting**
- CSV, JSON, and Excel import and export for every record type.
- Direct import of Nessus, OpenVAS/GVM, and Amazon Inspector scan
  results as tickets.
- jq transforms reshape any export into a format such as OSCAL. Export
  Recipes combine several exports into one document, such as a full
  System Security Plan.
- Exports can be saved as documents and rerun on a calendar schedule.
- Branded PDF export for tickets, assets, and documents.
- Global full-text search across tickets, documents, and assets.

**Administration**
- Local accounts, LDAP/Active Directory, and SAML 2.0 single sign-on.
- Platform-wide and per-tenant admin roles, with a last-login CSV for
  access reviews.
- A per-tenant calendar with recurring entries.
- Runtime branding: name, accent color, logo, font, and button style.
- Copy a whole configuration to another instance as a `.rain` bundle.

## Documentation

Start with the user guide. The other docs go deeper on specific topics.

| Read this | When you want to |
|---|---|
| [User guide](docs/user-guide.md) | Learn each screen, in sidebar order |
| [Architecture](docs/architecture.md) | Understand the design and deployment choices |
| [Code layout](docs/code-layout.md) | Find your way around the code and add to it |
| [Database schema](docs/database-schema.md) | See every table and how they relate |
| [Compliance templates](docs/compliance-templates/README.md) | Pick and import a starter register |
| [ITSM controls mapping](docs/itsm-controls-mapping.md) | See which controls need ticket and CMDB evidence |
| [EUCS assessment](docs/eucs-compliance-assessment.md) | See how RAIN fits the EU cloud certification scheme |

**Walkthroughs.** Each one runs a feature end to end against a live
instance.

| Walkthrough | Shows |
|---|---|
| [Event correlation](docs/correlation-showcase.md) | Folding repeat events and ML anomaly detection |
| [AI triage](docs/ai-triage-showcase.md) | An LLM triaging a security alert before a person opens it |
| [Drift detection](docs/drift-detection-showcase.md) | Catching an out-of-band infrastructure change automatically |
| [OSCAL SSP](docs/oscal-ssp-showcase.md) | Importing the FedRAMP High baseline and exporting a System Security Plan |
| [FedRAMP CR26](docs/fedramp-cr26-showcase.md) | Significant Change Notifications, SBOM, crypto modules, and ConMon under the 2026 rules |
| [FedRAMP 20x KSIs](docs/fedramp-ksi-showcase.md) | Publishing a Security Decision Record to a Trust Center |

## Stack

| Piece | Choice | Why |
|---|---|---|
| Edge | Caddy (Alpine) | Automatic HTTPS and reverse proxy |
| App | FastAPI and Jinja2, rendered on the server | No Node build or JS framework to patch |
| Database | Postgres | Full-text search built in |
| Multi-tenancy | One schema per tenant | Tenant isolation on a single Postgres instance |
| Auth | Local, LDAP, SAML 2.0 (`python3-saml`) | Standard libraries for SSO |
| Event intake | Built-in syslog listener | Runs in the worker, or inside the app container |
| Document storage | Local volume or S3-compatible | One small storage interface |
| Exports | CSV, JSON, Excel, PDF, iCalendar | Pure Python, no extra system packages |

The pgvector extension is enabled by default for a possible future
search feature. Nothing uses it today, and `ENABLE_PGVECTOR=false`
turns it off.

## Development

```sh
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest                             # unit tests, no database needed
TEST_DATABASE_URL=postgresql+asyncpg://rain:rain@localhost:5432/rain_test \
  pytest tests/test_integration.py
```

The app runs migrations on startup. To run them by hand, use Alembic
from `backend/`, for example `alembic -n control upgrade head`.

`DEBUG=true` in `.env` shows full tracebacks on error pages. Use it on a
local machine only, since tracebacks expose source paths and SQL.

## Support

Commercial support is available, including deployment help, SLAs, and
patch schedules that meet U.S. Government timelines for security fixes.
We also support air-gapped and controlled environments.

Contact: [inquiries@curated.systems](mailto:inquiries@curated.systems)

## Framework coverage

Starter content lives in
[`docs/compliance-templates/`](docs/compliance-templates/): 28
importable config bundles (registers and ticket field sets) and 16 jq
export transforms.

**Control registers you can import as assets**

| Framework | Controls |
|---|---|
| FedRAMP Rev 5 and NIST SP 800-53 Rev 5 | Low 424, Moderate 688, High 791 |
| FedRAMP 20x Key Security Indicators | 46 |
| ISO/IEC 27001:2022 Annex A | 93 |
| SOC 2 Type II, all five Trust Services Criteria | 60 |
| CMMC | Level 1: 17, Level 2: 110, Level 3: 24 more |

**FedRAMP reporting**

- OSCAL System Security Plan export.
- 2026 Consolidated Rules (CR26): SCN, VER, OCR, and Incident Report
  exports, plus SBOM, ConMon, and crypto module registers.
- 20x: Security Decision Record export.

**Registers you build from your own licensed copy:** BSI C5:2026 and
CSA CCM / STAR. RAIN ships the extraction scripts.

**Frameworks covered by the controls mapping.** These rely on the same
change, incident, and asset records, so they need no dedicated
template.
[`docs/itsm-controls-mapping.md`](docs/itsm-controls-mapping.md) maps
each requirement to those records:

| Region | Frameworks |
|---|---|
| Commercial | PCI DSS, SOX ITGC |
| European Union | NIS2, BSI IT-Grundschutz, ANSSI SecNumCloud, BIO, ENS |
| Canada | ITSG-33 / GC PBMM |
| Asia-Pacific | MAS TRM, MTCS SS 584, ACSC Essential Eight, ISM / IRAP |

In a reference FedRAMP High package, 33 of 409 implemented controls
depend on these records. The EU cloud certification scheme (EUCS) has
its own [assessment](docs/eucs-compliance-assessment.md).
