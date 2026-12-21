# Code layout and how to change it

Where things live, the conventions the code follows, and how to make
the most common kinds of change. [`architecture.md`](architecture.md)
explains the design. This doc covers where code lives and how to add
to it.

## Repository layout

```
docker-compose.yml, docker-compose.minimal.yml, Caddyfile, db/Dockerfile
charts/rain/                Helm chart, same deployment shapes as Compose
backend/
  Dockerfile, pyproject.toml
  alembic.ini
  migrations/control/       migrations for the control schema
  migrations/tenant/        migrations applied to every tenant schema
  src/rain/
    main.py                 app assembly: routers, nav, error handlers
    settings.py             the only place environment variables are read
    cli.py                  rain-web and rain-worker entry points
    worker_runtime.py       syslog listener and background loops
    db/                     models, engine and sessions, tenant provisioning
    core/                   security, roles, tenancy, config, nav, pagination
    modules/<feature>/      one router and service per feature area
    web/                    templates, CSS, JS, PDF rendering
  tests/
docs/                       see the documentation table in the root README
```

## Backend modules

Each feature area under `modules/` follows the same shape. Smaller
modules skip files they don't need.

| File | Holds |
|---|---|
| `router.py` | FastAPI routes. Reads the request, calls the service, renders a template or redirects. |
| `service.py` | The logic, as async functions that take an `AsyncSession` first. Unit tests call these directly. |
| `schemas.py` | Shared constants and small types, such as `TICKET_TYPES` or `FieldType`. |
| `nav.py` | Registers sidebar entries with `rain.core.nav_registry`. A count badge is an async `count_provider`. |

| Module | Owns |
|---|---|
| `setup` | First-run wizard. |
| `auth` | Local, LDAP, and SAML sign-in, sign-out, password reset, LDAP sync. |
| `admin` | Every Admin screen, platform and tenant. One large `router.py`, organized by section headers. `config_bundle.py` holds bundle export and import. |
| `assets` | Asset types, custom fields, assets, import and export. |
| `tickets` | The largest module: tickets and their views, Event Promotion Policies (`rules.py`), Platform Response Rules (`platform_events.py`), root cause (`rootcause.py`), the live feed (`live.py`, `live_bus.py`), syslog intake (`listener.py`, `syslog_framing.py`, `syslog_parser.py`, `event_formats.py`, `routing.py`), scanner parsers, notifications, import and export. |
| `catalog` | Service Catalog forms that create tickets. |
| `calendar` | Calendar entries, recurrence math (`recurrence.py`), the scheduled sweep (`sweep.py`), `.ics` import and export. |
| `documents` | Document repository: storage backends (`storage.py`), text and Markdown rendering (`textbody.py`), webhook refresh, acknowledgments. |
| `export_recipes` | Export Recipes, which combine several saved exports into one document. |
| `home` | The landing page. One route. |
| `portal` | The public client portal at `/portal/<slug>`. |
| `webhooks` | Outbound webhooks and Chat Completions calls, used by rules, documents, and escalation. |
| `search` | Full-text search and the record-number shortcut. |

### Shared layers

**`core/`** holds what every module uses:

| File | Purpose |
|---|---|
| `rbac.py` | Role guards: `require_login`, `require_admin`, `require_internal_admin`. |
| `tenancy.py` | Resolves the user and active tenant for each request. |
| `security.py`, `crypto.py` | Password hashing, session tokens, Fernet encryption. |
| `config_store.py` | Platform-wide config, cached in memory. |
| `tenant_config.py` | Per-tenant config, read fresh. |
| `nav_registry.py` | The sidebar tree. |
| `pagination.py` | `paginate()`, used by every list. |
| `url_safety.py` | SSRF check for outbound webhook and Slack calls. |
| `jq_transform.py`, `export_recipe.py` | jq export filters and recipes. |
| `export_columns.py`, `field_pack.py`, `user_names.py`, `xlsx_export.py` | Helpers for export screens and imports. |

**`db/`**: `control_models.py` and `tenant_models.py` (see
[`database-schema.md`](database-schema.md)), `base.py` (engine, sessions,
and the `schema_translate_map` setup), `provisioning.py` (new tenant
schemas), `migrate.py` (runs both Alembic chains at startup).

**`web/`**: `templating.py` (the shared Jinja environment), `pdf.py`
(PDF rendering and its `link_callback` guard), `nav.py`
(`build_nav_context`, used by nearly every signed-in page), `uploads.py`
(branding files and import staging), `safe_redirect.py` (the `next=`
redirect guard), `static/` (one CSS file and one JS file for the whole
app, plus `live.js`), and `templates/` (a folder per module, with shared
partials such as `base.html`, `_search_picker.html`, and
`_pagination.html` at the top).

### App assembly

`main.py`'s `create_app()` first imports each module's `nav` submodule,
which registers its sidebar entries as a side effect (hence the
`# noqa: F401`). It then imports each module's router and calls
`app.include_router(...)`. A new module needs both steps, or it won't
exist in the running app.

## Frontend conventions

The UI is server-rendered Jinja2, with no framework and no build step.

- **Shared modals live in `base.html`** whenever more than one page
  opens the same window, such as the root cause preview, the
  escalation result, and the full event view. A `.modal-overlay` with
  `data-modal` gets Escape, backdrop-click, and close-button handling
  from `app.js`.
- **`app.js` is one file with one `DOMContentLoaded` listener.** Each
  block finds its own elements and does nothing on pages that don't
  have them. `live.js` is the one separate script, loaded only on the
  live feed.
- **JavaScript hooks into `[data-*]` attributes.** Classes are for
  CSS, so templates can restyle elements without breaking scripts.
- **A filter bar used by two pages becomes a partial.**
  `tickets/_filter_bar.html` is the example: a macro file imported
  `with context` by both the list and the Kanban board.
- **A single tenant-wide value is a `tenant_config` key**, such as a
  label, flag, or page size, with no new column needed. See
  [Add a tenant-wide setting](#add-a-tenant-wide-setting).

## Pitfalls

Mistakes that have already cost debugging time here.

### Routing

**A bare `{param}` path segment matches any word.** Starlette tries
routes in order, so `POST /assets/{asset_id}` once shadowed
`POST /assets/types`, returning 422 errors. Give every numeric path
parameter a converter (`{asset_id:int}`). Ticket and document routes use
custom converters that only match real numbers (`INC-000001`), for the
same reason.

**An optional integer query parameter and an empty `<select>` option
don't mix.** A "clear this filter" option submits an empty string, and
FastAPI rejects `""` for an `int | None` parameter with a 422. Declare
the parameter as `str | None` and convert it with
`rain.core.query_params.optional_int`.

### Database and migrations

**Bind `schema_translate_map` to the engine.** Bound to a single
connection, it's lost after a commit, when the session checks out a new
connection and queries the wrong schema (`UndefinedTableError`).
`rain.db.base.tenant_session()` already does this correctly. Also skip
`db.refresh()` after a commit; sessions use `expire_on_commit=False`, so
the data is already there.

**Some Alembic operations ignore `schema_translate_map`.**
`op.add_column`, `op.drop_column`, and `op.bulk_insert` emit unqualified
SQL. Pass `schema=` explicitly to the column operations. For data
changes, read the schema from
`op.get_bind().get_execution_options()["schema_translate_map"][None]` and
qualify your SQL. `create_table`, `create_index`, and
`op.execute(<DDL construct>)` work fine. The tenant migration template
(`script.py.mako`) repeats this note in every new migration; keep it.

**Use `op.execute(CreateSequence(Sequence(...)))`.** The installed
Alembic version has no `op.create_sequence`.

**Use `Sequence(...).next_value()` for numbering.** Raw
`nextval('name')` text isn't schema-translated.

**Don't lazy-load relationships under `AsyncSession`.** Touching an
unloaded relationship raises `MissingGreenlet`. Query explicitly, or use
`selectinload` when reading.

**Don't call `logging.config.fileConfig` in migration `env.py`.** The
standard Alembic boilerplate does, and it silenced every `rain.*` logger
for the life of the process. `rain.cli` also passes `log_config=None` to
uvicorn for the same reason.

### Templates and CSS

**`[hidden]` loses to `display` rules.** `.btn` and `form.inline` set
`display`, which beats the browser's `[hidden] { display: none }`.
`app.css` has explicit `[hidden]` overrides for both; add one for any new
class that sets `display`.

**Selects in a shared form stack vertically.** `app.css` gives `select`
`width: 100%`. Put several selects in a `.filter-bar-controls` container
and give each `.filter-bar-select`.

**A `<select>` inside a hidden field still submits.** Hiding a field
doesn't stop it from being posted. Enforce rules like "only change items
can require approval" on the server too.

## Tests

`backend/tests/` has two kinds of tests.

- **About 190 fast unit tests** that need no database. They cover
  parsing (syslog framing and formats, CSV, field packs), recurrence
  math, rule matching, document helpers, jq transforms, the TLS syslog
  listener, and security regressions such as CSV formula injection,
  Markdown sanitization, SSRF checks, PDF path guards, and search
  snippet escaping.
- **30 integration tests** in `test_integration.py`, skipped unless
  `TEST_DATABASE_URL` points at a Postgres. They cover tenant
  provisioning, numbering, rule promotion, routing, documents, search,
  Platform Response Rules, escalation, root cause, config bundle round
  trips, Kanban scoping, and acknowledgments. Each is one scenario, so
  they won't catch many edge cases.

```sh
cd backend
pytest
TEST_DATABASE_URL=postgresql+asyncpg://rain:rain@localhost:5432/rain_test pytest tests/test_integration.py
```

The integration tests share one event loop per module
(`asyncio_default_fixture_loop_scope = "module"` in `pyproject.toml`),
because the database engine is cached globally.

**Gaps.** There are no HTTP-level tests through FastAPI's
`TestClient`, so routing and template bugs need manual checks. `admin`,
`portal`, `home`, LDAP and SAML sign-in, and most of `tickets.service`
have little or no coverage. When you change one of those areas, add a
test with the change.

For a pure function, copy the style of `test_pure_functions.py` or
`test_rules.py`. For anything that needs a database, add a case to
`test_integration.py`.

## How to make common changes

### Add a field to an existing table

1. Add the column to `tenant_models.py` (or, rarely,
   `control_models.py`). Only control models set an explicit schema.
2. Add a migration with the next number under
   `migrations/tenant/versions/` (or `control/`). Tenant migrations
   pass `schema=` on every column operation (see [Pitfalls](#pitfalls)).
3. Wire it through the service function, the route's form field, and
   the template.
4. Update [`database-schema.md`](database-schema.md).
5. If users will see it, update [`user-guide.md`](user-guide.md).

### Add a tenant-wide setting

Most settings need no new column.

1. Add a key with its default and a short comment to
   `DEFAULTS` in `rain/core/tenant_config.py`.
2. Read it with `get_tenant_config(db, "key")` (or `get_tenant_configs`
   for several). Write it with `set_tenant_config`.
3. If admins edit it, add a field to the right Admin screen, often
   Branding > Tenant defaults.
4. Document it in the Admin section of [`user-guide.md`](user-guide.md).

### Add a module

Copy a small module such as `home` or `webhooks`. `tickets` has too
much history to copy.

1. Create `modules/<name>/` with `__init__.py`, `router.py`, and
   `service.py`, plus `schemas.py` and `nav.py` if needed.
2. Register sidebar entries in `nav.py`.
3. In `main.py`, import the `nav` submodule next to the others and
   include the router. Both steps are required.
4. Put templates in `web/templates/<name>/`, extending `base.html`.
5. Add models and a migration for any new tables.
6. Add the module to the table above, and update
   [`database-schema.md`](database-schema.md) and
   [`user-guide.md`](user-guide.md) as needed.

### Add an Admin screen

Admin screens live in `modules/admin/router.py`. Guard platform screens
with `require_internal_admin` and tenant screens with `require_admin`,
which `client_admin` users also pass.

### Keep the docs in sync

Update the matching doc in the same change:

| Changed | Update |
|---|---|
| A table or column | [`database-schema.md`](database-schema.md) |
| A design choice, or a new module | [`architecture.md`](architecture.md), and the module table above |
| A new pitfall | [Pitfalls](#pitfalls) above |
| A deployment problem and its fix | [`troubleshooting.md`](troubleshooting.md) |
| Anything a user or admin would notice | [`user-guide.md`](user-guide.md) |
| A headline capability | The root [`README.md`](../README.md) |
