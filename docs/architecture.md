# RAIN architecture

How RAIN is built and why. For the quickstart see the root
[`README.md`](../README.md). For every table see
[`database-schema.md`](database-schema.md). For where code lives and how
to change it, including known pitfalls, see
[`code-layout.md`](code-layout.md). Deployment problems and their fixes
are in [`troubleshooting.md`](troubleshooting.md).

## Contents

- [Containers](#containers)
- [Deployment shapes](#deployment-shapes)
- [Multi-tenancy](#multi-tenancy)
- [Auth and roles](#auth-and-roles)
- [Navigation, config, and the frontend](#navigation-config-and-the-frontend)
- [Ticketing](#ticketing)
- [Document repository](#document-repository)
- [Home, search, and URLs](#home-search-and-urls)
- [Client portal](#client-portal)
- [Service Catalog](#service-catalog)
- [Configuration bundles](#configuration-bundles)
- [Pagination and tenant defaults](#pagination-and-tenant-defaults)

## Containers

| Service | Image | Role |
|---|---|---|
| `caddy` | `caddy:2-alpine` | Reverse proxy with automatic HTTPS. The only container on ports 80 and 443. |
| `app` | `python:3.12-alpine`, multi-stage build | The FastAPI web app (Uvicorn), with a server-rendered UI. |
| `worker` | Same image as `app`, different command | Syslog listener, rule engine, notifications, calendar sweep, LDAP sync, and the event retention sweep. Publishes its syslog ports directly, since syslog doesn't go through an HTTP proxy. |
| `db` | `postgres:17-trixie` | One Postgres instance: a `control` schema plus one `tenant_<slug>` schema per tenant. |

Two secrets live outside the database: `POSTGRES_PASSWORD` and
`APP_SECRET_KEY`. The secret key signs cookies and derives the Fernet
key that encrypts stored secrets such as the SMTP password. The
`bootstrap` scripts generate both into `.env` on first run. Everything
else is stored in Postgres and edited through the setup wizard and the
Admin console.

## Deployment shapes

The default deployment runs four containers. Each optional piece is
switched by a Compose profile and an `.env` setting, and the four
switches are independent:

| Drop | Set | Effect |
|---|---|---|
| `db` | `POSTGRES_URL` | Use an external or managed Postgres. |
| `caddy` | `WEB_FRONTEND=false`, `APP_BIND_ADDRESS=0.0.0.0` | Use your own reverse proxy or load balancer. |
| `worker` | `EMBED_WORKER=true` | Run the worker's services inside `app`. |
| Uploads volume | `S3_BUCKET` | Store document bodies in S3 or an S3-compatible service. |

The app code reads these as plain `Settings` fields. With
`embed_worker` on, `rain.main`'s lifespan starts
`rain.worker_runtime.WorkerServices`, the same object the standalone
`rain-worker` process runs. With `s3_bucket` set,
`rain.modules.documents.storage.get_storage()` returns the S3 backend.

The app's HTTP port is published on 127.0.0.1 unless `APP_BIND_ADDRESS`
says otherwise, and uvicorn trusts `X-Forwarded-*` headers only from
peers in `FORWARDED_ALLOW_IPS` (loopback and private ranges by default).

**Minimal mode** turns on all four switches: one `app` container and no
other infrastructure managed by RAIN. Layer `docker-compose.minimal.yml`
on top of the base file. It publishes the syslog ports on `app`, which
the base file leaves off to avoid a clash with the `worker` container.

Without `S3_BUCKET` in minimal mode, document bodies live in the
container's writable layer and are lost when the container is
recreated. Branding assets (the logo and portal background) are always
served from local disk, and every upload also writes a backup: to S3
when a bucket is set, otherwise to a `control.branding_assets` row. At
startup the app restores any missing file from that backup.

**Kubernetes.** The Helm chart in `charts/rain/` covers the same shapes.
An Ingress replaces Caddy, `worker.embedded` replaces `EMBED_WORKER`,
and `storage.s3.*` or `storage.persistence.*` replace the S3 settings
and the uploads volume. See [`charts/rain/README.md`](../charts/rain/README.md).
The chart is linted and rendered for each deployment shape; its first
install on a live cluster is still ahead.

## Multi-tenancy

RAIN uses one Postgres schema per tenant.

- The `control` schema holds platform-wide data: tenants, users,
  sessions, roles, global config, auth providers, syslog routing rules,
  and the platform audit log.
- Each `tenant_<slug>` schema holds that tenant's assets, custom
  fields, tickets, events, rules, documents, calendar, and tenant
  config. See [`database-schema.md`](database-schema.md) for the full
  list.
- Postgres can't enforce foreign keys across schemas. References from a
  tenant schema into `control`, such as `assets.owner_user_id`, are
  plain integers checked by the application.

### Migrations

There are two Alembic chains, both configured in one `alembic.ini`
through named sections (`[control]` and `[tenant]`):

- `migrations/control/` runs once, against the `control` schema.
- `migrations/tenant/` runs against every tenant schema. Tenant models
  declare no schema, and SQLAlchemy's `schema_translate_map`
  (`{None: "tenant_acme"}`) points every table, including
  `alembic_version`, at the right schema when the statement runs.

`rain.db.migrate` runs both chains in a thread (`asyncio.to_thread`),
because Alembic's `command.upgrade` calls `asyncio.run` itself.
`rain.db.provisioning.provision_tenant()` creates a schema and upgrades
it to head. `reconcile_all_tenant_schemas()` runs at every app and
worker startup, so a release that adds tenant tables needs no manual
step per tenant.

### Request-time tenant resolution

`rain.core.tenancy` resolves session, then user, then active tenant on
every request, with no caching. That's why deactivating a tenant takes
effect immediately.

- `client` and `client_admin` users are pinned to their one tenant.
- `internal_admin` users store their current choice on the session row,
  set by the tenant switcher.

`get_tenant_db()` opens a session with the tenant's
`schema_translate_map` bound at the engine level, so route code queries
`rain.db.tenant_models` as usual and lands in the right schema.

## Auth and roles

**Sign-in methods.** RAIN supports local email and password (Argon2id,
or PBKDF2-HMAC-SHA256 when `FIPS_PASSWORD_HASHING=true`), LDAP/Active
Directory (bind authentication plus periodic user and group sync), and
SAML 2.0 (`python3-saml`). Local and LDAP users sign in through the
password form, and `rain.modules.auth.provider.authenticate_user` picks
the method from `User.auth_source`. SAML uses a redirect flow
(`/auth/saml/login`, the IdP, then `/auth/saml/acs`) and ends by
creating the same kind of session.

**Sessions** are stored in `control.sessions`. The cookie holds a random
token and the database stores only its SHA-256 hash, so a database leak
can't be replayed as a session. Signing out deletes the row.

**Password reset** works the same way. `control.password_reset_tokens`
stores only a token hash, and each token works once and expires after
an hour. Reset is available only when an SMTP relay is configured, and
only for local accounts. The response is identical whether or not the
email matches an account. Completing a reset signs that user out
everywhere.

**Rate limits.** `rain.core.rate_limit` caps failed sign-ins at 10 per
account and 50 per client address in 15 minutes, and reset requests at
5 per account and 20 per address an hour. Counters live in each web
process. Sign-ins for unknown accounts still run a password hash, so
timing doesn't reveal which emails exist. Hashing runs on a worker
thread to keep the event loop free.

**Roles** live in the `control.roles` table, so adding a role is a data
change, without a code change. Three are seeded:

| Role | Scope |
|---|---|
| `internal_admin` | Platform operator. Every tenant and every setting. |
| `client_admin` | One tenant, with admin rights over that tenant's settings. |
| `client` | One tenant, no admin functions. |

Routes pick one of three guards from `rain.core.rbac`:

- `require_login`: any signed-in user.
- `require_admin`: `internal_admin` or `client_admin`. Used for tenant
  settings such as ticket statuses, groups, approval flows, webhooks,
  and rules.
- `require_internal_admin`: platform settings such as branding,
  tenants, users, auth providers, SMTP, and syslog routing.

Tenant-scoped routes need no extra filtering, because `get_tenant_db` is
already bound to the caller's one active tenant. The Admin menu mirrors
this split into Platform Administration and Tenant Administration.

**API docs.** FastAPI's public `/docs`, `/redoc`, and `/openapi.json` are
turned off and replaced with copies behind `require_internal_admin`.
They document the same server-rendered routes the UI uses. RAIN has no
separate REST API. External systems react to RAIN through webhooks and
Platform Response Rules.

## Navigation, config, and the frontend

**Sidebar.** `rain.core.nav_registry` is a registry that modules add
`NavNode`s to at import time. The tree is built per request, filtered by
role, with dynamic children (such as Assets > By Type) supplied by a
`children_provider`. `base.html` renders it recursively.

**Runtime config.** `control.global_config` is a typed key/value table.
`rain.core.config_store` caches it in each process and keeps `app` and
`worker` in sync through Postgres `LISTEN`/`NOTIFY`, so no Redis is
needed. Branding (instance name, accent color, logo, font, look) is
instance-wide. Font and look come from fixed lists and are checked on
save, because their values are written into the page: the font into an
inline `<style>` block, the look into `<html data-theme="...">`, which
`app.css` styles per theme. Per-tenant settings live in each tenant's
`tenant_config` table (`rain.core.tenant_config`) and are read fresh.

**Frontend.** The UI is server-rendered Jinja2 with one hand-written
CSS file and one JavaScript file (`static/js/app.js`), with no
framework and no build step. The original plan included htmx, Alpine,
and Tailwind. The actual interactions turned out to be small enough for
plain JavaScript, and dropping the libraries removed a JS supply chain
to track for CVEs. The live event feed has its own small WebSocket
client, `static/js/live.js`, loaded only on that page.

## Ticketing

### Event intake

**Transports.** The worker runs a hand-written RFC 3164 / RFC 5424
parser (`rain.modules.tickets.syslog_parser`), so the image carries no
third-party syslog library. It listens on:

- UDP and TCP on `SYSLOG_PORT` (default 5514). TCP messages are
  separated by newlines (RFC 6587 non-transparent framing).
- TLS on `SYSLOG_TLS_PORT` (default 6514), described below.

Intake is push-based. Point a syslog-ng destination at the worker:

```
destination d_rain {
    network("<rain-host>" port(5514) transport("tcp"));
};
log { source(s_src); destination(d_rain); };
```

**Syslog over TLS (RFC 5425).** The TLS listener starts only when
`SYSLOG_TLS_CERT_FILE` and `SYSLOG_TLS_KEY_FILE` point at a PEM
certificate and key. It requires TLS 1.2 or later. Plain TCP and UDP
keep running, so you can move senders over one at a time.

RFC 5425 requires octet-counted framing (`MSG-LEN SP SYSLOG-MSG`). The
TLS listener reads it, and also accepts newline-separated messages,
since some senders use that over TLS. It detects the framing per
message (`rain.modules.tickets.syslog_framing`). A declared length over
32 KiB closes the connection.

To require client certificates (mutual TLS), set
`SYSLOG_TLS_CLIENT_CA_FILE` to a PEM CA bundle. Each sender must then
present a certificate that chains to it. To trust a sender's
self-signed certificate, add that certificate to the bundle. The worker
log records each client certificate's CN on connect.

If a configured certificate, key, or CA file is missing or invalid, the
worker refuses to start, so a broken TLS setup shows up right away.

A matching syslog-ng destination. The `syslog()` driver uses
octet-counted framing:

```
destination d_rain_tls {
    syslog("<rain-host>" port(6514) transport("tls")
        tls(
            ca-file("/etc/syslog-ng/rain-ca.pem")
            # For mutual TLS:
            cert-file("/etc/syslog-ng/sender.crt")
            key-file("/etc/syslog-ng/sender.key")
            peer-verify(required-trusted)
        )
    );
};
log { source(s_src); destination(d_rain_tls); };
```

In Compose, mount the certificate folder into the container that runs
the listener (see the TLS comment in `.env.example`). In Helm, set
`syslog.tls.enabled`, `syslog.tls.secretName`, and optionally
`syslog.tls.clientCaSecretName`.

**Busy feeds.** Each listener hands raw lines to a bounded in-memory
queue (`SYSLOG_QUEUE_SIZE`, default 20000), and a fixed pool of
`SYSLOG_WORKERS` (default 8) drains it into the pipeline. When the
queue fills, TCP and TLS connections pause reading until it drains, so
senders slow down and nothing is lost. UDP has no flow control, so
datagrams that arrive at a full queue are dropped and counted, with a
rate-limited warning in the worker log. For feeds that cannot afford
loss, send over TCP or TLS. On shutdown the worker drains the queue
for up to 10 seconds before it stops.

Each worker session uses the database pool, sized by `DB_POOL_SIZE`
and `DB_MAX_OVERFLOW` (10 each by default). Keep `SYSLOG_WORKERS`
below their sum.

**Metrics.** The worker serves Prometheus text metrics on
`METRICS_PORT` (default 9102, set 0 to turn it off) at `/metrics`:
events received per transport, dropped by reason, processed by
outcome (stored, discarded, unrouted, failed), backpressure pauses,
tickets created, repeats folded, anomaly models scored and fired,
processing latency, queue depth and capacity, and cached models. The
worker log also prints a one-line summary of the same counters once a
minute.

**Message formats.** `syslog_parser` strips the envelope (priority,
timestamp, host, tag). `rain.modules.tickets.event_formats` then looks
at the message body and recognizes, in this order:

1. CEF (`CEF:...`), which most SIEMs and EDRs can emit, Wazuh included.
2. A JSON object.
3. Splunk-style `key=value` pairs (at least two). This check runs last
   because it's the loosest and would misfire on a CEF extension.

For a recognized body, the extracted fields go in
`SyslogEvent.parsed_fields`, and `SyslogEvent.message` becomes a
one-line summary (CEF's Name, a JSON `message`/`msg`/`rule.description`/
`full_log`, or a `msg=`/`message=`/`description=` pair). The live feed,
ticket titles, and policy matching all see that summary. Anything else
is stored as plain text.

**Tenant routing.** An event's tenant isn't known when it arrives, so
the routing rules (`control.syslog_source_map`) live in the `control`
schema. Rules match on host and program patterns, run in order, and the
first match wins. A rule can also discard matching events. Events that
match nothing are dropped with a warning in the worker log. Admin >
Syslog Sources manages the rules. A `.*` regex pattern works as a
catch-all. See `rain.modules.tickets.routing`.

**Storage and the live feed.** Each routed event is written to that
tenant's `syslog_events` table. A retention sweep trims the table to
the tenant's `event_retention_hours` (default 12) and never deletes an
event that became a ticket. Each event is also published on a
per-tenant `NOTIFY` channel (`rain.modules.tickets.live_bus`).

The live feed (`GET /tickets/live`, WebSocket `/tickets/live/ws`) sends
the last 50 events on connect, then streams new ones. Filtering by
severity or text happens in the browser, so the WebSocket only pushes
from server to client. Each pushed event carries the first 500
characters of the message. `GET /tickets/live/{event_id}/full` returns
the complete event for the shared modal, which a ticket's "Source
event" field also opens.

### Event Promotion Policies

Each stored event is checked against the tenant's active `ticket_rules`
in `sort_order` (`rain.modules.tickets.rules.evaluate_and_promote`).
`TicketRule.promotion_type` decides how a policy turns events into
tickets:

- **`single`**: a regex match on message, host, or program creates a
  ticket. A policy that creates change tickets also sets a default
  24-hour change window and can attach an approval flow.
- **`repetition`**: if an open ticket of the same type already has the
  computed title, the event folds into it and the ticket is marked
  problematic. Otherwise it creates a ticket. The ticket keeps a repeat
  count and the time of the latest repeat. The first repeat adds a
  comment, and after that at most one summary comment per 15 minutes
  ("N repeat occurrences since ..."), so a flood stays readable. A
  transaction-scoped advisory lock on the title means parallel workers
  open exactly one ticket for the same repeat.
- **`ml_anomaly`**: scores every matching event against an online model
  per rule and group key, and creates a ticket when the score crosses a
  threshold after a warm-up period.

`single` and `repetition` policies are first-match-wins, so one event
never creates two tickets that way. Every active `ml_anomaly` policy
still scores every event, whatever ran before it.

**The ML model.** Features are deliberately small and numeric:
severity, message length, and hour of day. Each policy picks one of
three `river.anomaly` detectors (`rules.ML_ALGORITHMS`):

| Detector | Good at |
|---|---|
| Half-Space Trees (default) | Point anomalies |
| Local Outlier Factor | Contextual anomalies, at a higher cost per event |
| One-Class SVM | A stable definition of normal |

These are the three `river` detectors that work without labeled data.
The model's pickled state is stored on `TicketRuleState.ml_model`.
The worker keeps live models in memory (`rules.ml_cache`) and
checkpoints each one every 1000 events, after 30 seconds with unsaved
changes, when it fires, and at shutdown, so scoring a busy feed costs
no database write per event. Local Outlier Factor keeps a sliding
window of the most recent 1000 points, which caps its memory and cost
per event. Only this module writes that
column, so unpickling it never handles outside input. A running mean
and variance per feature (`ml_feature_stats`) lets a ticket say which
feature was furthest from normal, and by how many standard deviations.

A `repetition` policy can also run the ML check as a sidecar
(`ml_sidecar_enabled`, on by default for new policies). A hit there
adds a comment to the ticket the event already landed in. The policy
list shows each model's training progress, such as "115/250 training"
or "Live".

**Root cause assistance** (`rain.modules.tickets.rootcause`) computes
two simple signals for a ticket: the host, program, and time spread of
the events promoted into it, and similar closed tickets found with the
same full-text search the search bar uses. These are leads for the
person investigating. It can run on demand from the ticket page (with a preview
before posting) or from a Platform Response Rule when a ticket closes.
The rule version can also send those signals to a Chat Completions
webhook and post the model's hypothesis, with the signals attached
below it. If that call fails, it posts the plain analysis instead.

**Ticket numbers** (`INC-000123`, `VULN-000045`, `CHG-...`) come from a
Postgres sequence per tenant schema. They're allocated through
`Sequence(...).next_value()`, because `schema_translate_map` doesn't
rewrite raw SQL text.

### Platform Response Rules

`rain.modules.tickets.platform_events` reacts after a ticket or
document already exists. Triggers:

- An incident, vulnerability, or change is created.
- One of those is closed.
- A change's approval flow clears its last step.
- A document's acknowledgment requirement is set or reset.

Every active rule that matches the trigger runs. Actions:

- Notify through Slack or email.
- Call a webhook, or a Chat Completions API for AI triage.
- Attach a document or asset.
- Mark the ticket problematic.
- Analyze root cause.
- Add a watcher.

Ticket-only actions report themselves as skipped on a document trigger.
Every firing, and each action's result, is logged to
`platform_event_triggers` and to the ticket's activity feed, so a
failed Slack post still shows the rule matched.

The rule page shows a rule's actions as a left-to-right flowchart, in
the same order they fire.

### Notifications, watchers, and escalation

**Notifications** (`rain.modules.tickets.notifications`) send email
through `aiosmtplib` and Slack through an incoming webhook. The SMTP
relay is instance-wide. Who gets notified is set per tenant in
notification channels. Both store their secrets Fernet-encrypted.

**Watchers** (`TicketWatcher`) get email about new comments and status
changes. A watcher is either a user or a bare email address. Reporters
and assignees are added automatically. Users can also toggle "Watch"
themselves, and a rule can add watchers.

**Escalation.** A tenant can pick one webhook as its escalation webhook
(Admin > Branding). When one is set, an Escalate button appears on
tickets, list and board menus, and the portal. It calls
`rain.modules.tickets.service.escalate_ticket` for that one ticket. The
result appears in a modal and is logged twice: as a short activity line
with the HTTP status, and as a comment holding the response body,
capped at 4,000 characters.

### Views, import, and export

**Kanban.** `GET /tickets/kanban` shows the same query as the ticket
list, with the same filters. Both views share
`tickets/_filter_bar.html`, so their filters can't drift apart. The
board shows up to 500 tickets on one page, with a banner suggesting
narrower filters past that. Columns are statuses by default, or
assignees with `group_by=assignee`, optionally narrowed to one group's
members. Dragging a card calls a small JSON endpoint
(`/kanban-status` or `/kanban-assignee`). The card moves at once and
moves back if the server refuses. The server re-checks that an assignee
is allowed. Tickets on a deleted status or with an assignee outside the
current set get their own extra column, so nothing disappears.

**Export.** Tickets and assets export to CSV, JSON, or Excel with a
column picker that covers built-in columns and custom fields. Ticket
custom fields share the `custom_fields` table with asset fields,
separated by a `scope` column.

**jq transforms.** A JSON export can run through a jq filter
(`rain.core.jq_transform`) to produce a standard format such as OSCAL.
The filter comes from an uploaded `.jq` file or a saved document. A
filter that fails shows an error on the export form. Export Recipes
(`rain.core.export_recipe`) run several saved exports and combine them
with one more jq filter, for example into a full System Security Plan.
The packaged transforms are in
[`compliance-templates/transforms/`](compliance-templates/transforms/).

Two jq lessons from building those transforms, both covered by
`tests/test_jq_transform.py`:

- In jq, an object built with `+` produces no output at all if any one
  part evaluates to `empty`. A helper that returned `empty` for a blank
  optional field dropped the whole ticket from the export. Helpers now
  return `[]` or `null` instead.
- OSCAL requires a unique UUID on every object. The transforms derive a
  stable one from each row's CI number, plus a one-character salt so a
  requirement and its first statement don't collide.

**Import.** Ticket import is create-only and supports CSV, JSON,
Nessus (`.nessus`), OpenVAS/GVM XML, and Amazon Inspector JSON. Each
scanner parser turns its file into the same rows a CSV would produce,
with vendor-neutral column names (`vuln_scan_columns.SCAN_COLUMNS`), so
one mapping screen and one field template cover all three. XML is
parsed with `defusedxml`. Change tickets can't be imported, because
they need an approval flow.

Re-importing is safe. An optional dedup key
(`Ticket.external_finding_key`, unique) leaves an existing open finding
alone and reopens a closed one. Scanner parsers build the key
themselves, prefixed `nessus:`, `openvas:`, or `inspector:`. For CSV,
build it into one column before upload. The key is set when the ticket
is constructed, so a race fails cleanly before any ticket exists.

## Document repository

**Storage.** `rain.modules.documents.storage` defines a small
`StorageBackend` (`save`, `read`, `delete` on a string key) with two
implementations. `LocalStorageBackend` writes under
`{uploads_dir}/documents/<tenant_schema>/`. `S3StorageBackend` writes
the same key under a `documents/` prefix, and `s3_endpoint_url` makes it
work with MinIO and other S3-compatible services. `make_storage_key()`
namespaces by tenant and keeps only the file's base name, so a filename
like `../../etc/passwd` can't escape.

**Access.** Documents are never served from a static mount. Only
`/media/branding` is public, because the login page needs the logo.
Documents download through `GET /documents/{id}/download`, which
requires a session in the right tenant and always sends
`Content-Disposition: attachment`, so a browser never renders an upload
inline.

**Records.** Documents are numbered `DOC-000123` from a per-tenant
sequence. `document_links` links a document to assets or tickets
(`linked_type` plus a plain integer `linked_id`).
`rain.modules.documents.service` is the only code that touches either
table. You can attach a document from an asset or ticket page, which
creates the document and the link in one step.

**Rendering.** Plain text and Markdown documents can be edited inline
(`rain.modules.documents.textbody`). Markdown is converted with
Python-Markdown and then sanitized with a tag allowlist, because
Python-Markdown passes raw HTML through. The same renderer feeds the
editor preview, PDF export, Home, and the portal.

**Webhook refresh.** A document can pull its content from a webhook:
manually, on a calendar schedule, or every time it's viewed
(`refresh_on_view`). A failed call never overwrites the stored body.
Home refreshes several documents at once: the webhook calls run
concurrently, then the results are saved one by one, because an
`AsyncSession` can't be shared between concurrent tasks.

**Change alerts.** With `alert_on_change` set, any real change to a
document's content (from a refresh or an inline edit) raises a
synthetic `SyslogEvent` (host `documents`, program = the document
number) with a short diff. It runs through the normal Event Promotion
Policy pipeline. Line endings and a trailing newline don't count as a
change. Change approvals use the same pattern (host `changes`).

**Drift detection** needs no code of its own. It combines a
webhook-populated document, a calendar entry that refreshes it on a
schedule, and a change alert that a policy turns into a ticket. Because
the event's program is the document number, a policy can target one
monitored document. See
[`drift-detection-showcase.md`](drift-detection-showcase.md).

**Tags** are a `text[]` column, at most 20 per document, de-duplicated
without regard to case. The list view filters by exact tag. The
documents Kanban board groups by tag or by owner. Dragging between tag
columns swaps that one tag and leaves the others alone. Dragging
between owner columns reassigns the owner, after the same server-side
check the ticket board uses.

**Reviews and acknowledgment.** These were built for compliance
evidence:

- `next_review_at` is an optional review date. It's separate from the
  calendar, so an owner can flag a review without setting up a
  recurring entry.
- `DocumentAcknowledgment` stores one row per document and user. A
  second "I have read this" moves the timestamp forward without adding
  a row, because the evidence that matters is who has read the current
  version.
- An acknowledgment can be required of a group or a user, the same
  shape as change approvers. `ack_requested_at` marks when the
  requirement was last issued. People count as pending until they
  acknowledge after that time, so re-requesting puts everyone back on
  the list. Required people get an email, and the
  `document_pending_acknowledgment` rule trigger fires.

**Calendar link.** `CalendarEntry.document_id` ties an entry to a
document. It backs the document's Calendar tab and the entry form's
"Related document" picker.

## Home, search, and URLs

**Home** (`GET /home`) is where `/` sends a signed-in user. It shows
every document flagged `show_on_landing_page`, rendered with the same
code as the editor preview, or a welcome message if none are flagged.

**Search** is Postgres keyword full-text search.

- `tickets.search_vector` and `documents.search_vector` are generated
  `tsvector` columns with a GIN index, weighted so numbers and titles
  outrank descriptions and tags. They index metadata only, without
  document file contents.
- Tags need an `IMMUTABLE` SQL wrapper function per tenant schema,
  because Postgres requires generated columns to use immutable
  functions and `array_to_string` isn't marked immutable.
- `rain.modules.search.service.search()` runs one ranked query per
  record type (`websearch_to_tsquery`, `ts_rank`) and merges the
  results in Python. Highlights use sentinel markers. The whole snippet
  is escaped first, then the markers become `<mark>` tags, so user text
  can't inject HTML.
- Typing a record number (`INC-000001`, `DOC-000004`, `CI-000001`) jumps
  straight to that record.

**URLs.** Tickets and documents use their numbers in URLs
(`/tickets/INC-000001`). Custom path converters restrict the pattern to
real number shapes so these routes can't shadow literal routes like
`/tickets/new`. A bare integer ID still works, for old links.

## Client portal

`rain.modules.portal` serves one page per tenant at
`/portal/<tenant-slug>`, with or without a session. The tenant comes
from the URL, so the portal can't use `get_tenant_db`. That's why it's a
separate module. `_resolve_portal_access` is the one gate every portal
action goes through.

**Settings** (Admin > Branding):

- `portal_require_auth`: off means anyone with the link can report
  anonymously.
- `portal_branded`: off shows a plain page with only the tenant's name,
  for sharing outside the organization.

A signed-in user from a different tenant always gets a 403.

**Tabs.** Everyone sees Today's events (calendar entries and change
windows for today), Request something (the Service Catalog), and Report
a problem. Signed-in visitors also get search, Pending actions (their
change approvals and required acknowledgments), and the Document
archive. A visitor's own tickets open in a read-only timeline modal,
limited to tickets they reported or are approving. Any other ticket
returns 404, so a visitor can't tell whether it exists.

**Trust Center.** Documents marked `is_shareable` appear in a tab that
anyone can open, even on a tenant that requires sign-in. In that case
an anonymous visitor sees only that tab. Downloads go through a public
route that returns 404 for any document that isn't shareable. The tab
label is configurable (`portal_shareable_documents_label`).

## Service Catalog

`rain.modules.catalog` lets a tenant define request forms
(`ServiceCatalogItem`, up to 10 `ServiceCatalogField`s each). Admins
build them under Admin > Tenant Administration > Service Catalog. Users
fill them in at `/catalog` or in the portal's Request something tab.

A submission is validated, then becomes an ordinary ticket through
`create_ticket`. The answers become the ticket description, as JSON or
`key=value` lines, depending on the item. Only change items can require
approval; the admin form and the server both enforce it. The ticket
links back to the catalog item.

A field's options or default can come from a document
(`resolve_field_source`): the whole body, regex matches (multiline mode
only, so a pattern can't run past the end of a line), or JSONPath
results. If the document or pattern is broken, the form falls back to
the static options. The admin's Preview button shows the error instead.

`ApprovalFlow.notify_syslog_on_approval` raises a synthetic syslog
event when a change is fully approved, using the same pattern as
document change alerts.

## Configuration bundles

`rain.modules.admin.config_bundle` exports and imports configuration
(never tickets, assets, or documents) as one JSON file. There are two
independent kinds:

- **Platform bundle**: branding, SMTP relay, LDAP and SAML settings, and
  syslog routing rules.
- **Tenant bundle**: asset types, custom fields, ticket statuses, groups
  and local users, notification channels, webhooks, approval flows,
  Event Promotion Policies, Platform Response Rules, Service Catalog
  items, export profiles, and export recipes.

Cross-references inside a bundle use names, since database IDs mean
nothing on another instance. Import updates matching rows by name or
key instead of duplicating them. The exception is local users: an
existing account is never overwritten.

References to actual data, such as a rule that attaches a specific
document, can't carry over. They're dropped with a note in the bundle's
`warnings` list. Trained ML state is never exported.

Secrets are left out unless the exporting admin opts in
(`include_secrets`). With that option, they're decrypted on export and
re-encrypted with the target instance's key on import, because each
install has its own `APP_SECRET_KEY`. A bundle with secrets is a
plaintext file; store it accordingly.

The starter bundles in [`compliance-templates/`](compliance-templates/)
use this same format.

## Pagination and tenant defaults

`rain.core.pagination.paginate()` is the one pagination helper. Its
default page size is 25, and each tenant can change it under Admin >
Branding > Tenant defaults, from a fixed list (10, 25, 50, 100, 200).
Every tenant list reads that setting. Platform lists (tenants, users,
syslog sources) live in the `control` schema and use the default.

The Normal/Condensed row toggle is separate: it's a client-side CSS
class saved in `localStorage`, and changes spacing only.

**Custom JavaScript.** Tenant defaults also hold `app_custom_js` and
`portal_custom_js`: raw HTML or script for analytics or a chat widget.
They render unescaped on the app and portal pages. Only an
`internal_admin` can set them, and they never render for an
`internal_admin`, because a tenant's script would otherwise run with
platform admin rights.
