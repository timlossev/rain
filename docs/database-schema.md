# Database schema

A map of every table in RAIN: what it's for and how it relates to the
others. The code is the source of truth, and this doc should agree with
it:

- **Models**: `backend/src/rain/db/control_models.py` (the `control`
  schema) and `backend/src/rain/db/tenant_models.py` (applied once per
  tenant). Each model's docstring explains why it's shaped the way it
  is.
- **Migrations**: `backend/migrations/control/versions/` (11) and
  `backend/migrations/tenant/versions/` (58). Each chain is numbered
  `0001`, `0002`, and so on, so the numbers double as a build history.
  The tenant chain's latest number appears as "Build" in the app's user
  menu.

When you change a model, add a migration to the matching chain and
update this doc in the same change. See
[`code-layout.md`](code-layout.md#add-a-field-to-an-existing-table).

## Two kinds of schema

RAIN uses one Postgres schema per tenant:

- **`control`** holds platform-wide data: tenants, every user, sessions,
  and instance branding.
- **`tenant_<slug>`** holds one organization's data: tickets, assets,
  documents, and so on. Every tenant schema has the same tables,
  selected per request through SQLAlchemy's `schema_translate_map`
  (see `rain.db.base`).

Postgres can't enforce a foreign key across schemas. A tenant column
that points at `control`, such as a ticket's `assignee_user_id`, is a
plain integer checked by the application. The tables below mark these
as **cross-schema**.

## `control` schema

| Table | Purpose |
|---|---|
| `tenants` | One row per tenant: `slug` (used in URLs), `name`, `schema_name`, `is_active`. |
| `roles` | Roles, seeded with `internal_admin`, `client_admin`, and `client`. A table, so adding a role needs no migration. |
| `users` | Every user. `tenant_id` is NULL for `internal_admin` and required otherwise. `auth_source` (`local`, `ldap`, `saml`) decides whether `password_hash` applies. `last_login_at` is set on every successful sign-in and backs the last-login CSV for access reviews. |
| `sessions` | Server-side sessions. Stores only a SHA-256 hash of the cookie token. `active_tenant_id` is the tenant an `internal_admin` is currently viewing. |
| `password_reset_tokens` | Single-use reset tokens, valid for an hour, for local accounts only. Stores only a hash. |
| `global_config` | Instance-wide settings (instance name, accent color, logo, font) as key/value JSONB. Cached in memory and refreshed through `LISTEN`/`NOTIFY` (`rain.core.config_store`). |
| `branding_assets` | Backup copies of the logo and portal background, used to restore them at startup when no S3 bucket is configured. |
| `auth_providers` | One row each for `local`, `ldap`, and `saml`. Plain settings go in `config` (JSONB); secrets such as the LDAP bind password go in `config_encrypted` (Fernet). |
| `syslog_source_map` | Routes incoming syslog events to a tenant by host and program pattern, in `sort_order`, first match wins. `action="discard"` drops matching events. Lives in `control` because the tenant isn't known yet when an event arrives. |
| `audit_log` | Platform-level changes: tenants, users, roles, branding. Tenant schemas have their own `audit_log`. |

## Tenant schema

### Assets and custom fields

| Table | Purpose |
|---|---|
| `asset_types` | Asset categories the tenant defines. None ship by default. `key`, `name`, `icon`, `sort_order`. |
| `custom_fields` | Field definitions for assets and tickets, split by `scope` (`asset` or `ticket`). For asset fields, NULL `asset_type_id` means every type. For ticket fields, NULL `ticket_type` means every ticket type. `field_type`: text, number, boolean, date, url, email, select. |
| `assets` | One inventory item: `ci_number` (`CI-000123`), type, `name`, `external_id` (matched against a syslog event's host for auto-linking), `status`, and `owner_user_id`, `created_by`, `updated_by` (cross-schema). |
| `asset_field_values` | Custom field values, one row per asset and field, JSONB `value`. |

### Exports

| Table | Purpose |
|---|---|
| `export_profiles` | A saved export: columns, headers, order, and format, for assets or tickets (`scope`). `jq_document_id` names a saved jq filter. `save_to_document`, `destination_document_id`, and related columns write the output into a document instead of a download. |
| `export_recipes` | A named list of steps plus an optional assembly jq filter that merges their outputs into one document, such as an OSCAL System Security Plan. Has the same destination columns as `export_profiles`. |
| `export_recipe_steps` | One step: an export profile to run, a label for its output, and an optional jq filter of its own. |

### Tenant configuration

| Table | Purpose |
|---|---|
| `tenant_config` | Per-tenant settings as key/value JSONB, read fresh every time (`rain.core.tenant_config`). Examples: `event_retention_hours`, `default_page_size`, `escalate_button_label`, the portal flags, and the custom JavaScript snippets. |

### Syslog events and Event Promotion Policies

| Table | Purpose |
|---|---|
| `syslog_events` | Received events routed to this tenant, trimmed by the retention sweep. `message` is the parsed summary; `raw` and `parsed_fields` keep the rest. `event_format` is `plain`, `cef`, `json`, or `kv`. `promoted_ticket_id` points at the ticket an event became, and those events are never trimmed. |
| `ticket_rules` | Event Promotion Policies. `promotion_type` is `single`, `repetition`, or `ml_anomaly`. A change policy can carry `approval_flow_id`. The ML columns (`group_by`, `window_minutes`, `ml_score_threshold`, `ml_warmup_count`, `ml_algorithm`, `ml_sidecar_enabled`) apply to `ml_anomaly` policies and to `repetition` policies with the ML sidecar on. |
| `ticket_rule_states` | ML state per policy and group key: the pickled `river` model (`ml_model`), events seen (`ml_event_count`), running per-feature statistics (`ml_feature_stats`), and `last_triggered_at` for the cooldown. |

### Groups and approvals

| Table | Purpose |
|---|---|
| `groups` | A named set of users, used for approval steps and acknowledgments. `source` is `local` or `ldap`, with `ldap_dn` for synced groups. |
| `group_memberships` | Group and user pairs. `user_id` is cross-schema. |
| `approval_flows` | A reusable, ordered approval process. `is_default` preselects it on the New Change form. `notify_syslog_on_approval` raises a syslog event when the last step clears. |
| `approval_flow_steps` | One step, with either `approver_group_id` or `approver_user_id` (the app enforces one), plus `sort_order` and `label`. |
| `change_approvals` | One ticket's running approval: `flow_id`, `current_step_order`, `overall_status` (`pending`, `approved`, `rejected`). One per ticket. |
| `change_approval_decisions` | One approve or reject decision. `step_label` is copied at decision time, so editing the flow later doesn't rewrite history. `decided_by_user_id` is cross-schema. |

### Tickets

| Table | Purpose |
|---|---|
| `ticket_statuses` | The tenant's statuses: `key`, `label`, `color`, `is_closed`, `is_active`, `sort_order`. `tickets.status` stores the key as a string, checked by the app. |
| `tickets` | The ticket: `ticket_number` (`INC-`, `VULN-`, or `CHG-000123`), type, title, description, status, severity, `asset_id`, where it came from (`source_event_id`, `source_rule_id`, `source_ticket_id`, `source_catalog_item_id`), the change window (`start_date`, `end_date`), `is_problematic`, `assignee_user_id` and `reporter_user_id` (cross-schema), `reported_anonymously`, `closed_at`, and `external_finding_key` (unique, used to de-duplicate imports). `search_vector` is a generated column. |
| `ticket_field_values` | Ticket custom field values, same shape as `asset_field_values`. |
| `ticket_comments` | Comments on the activity feed. `author_user_id` is NULL for system comments, such as root cause analysis. |
| `ticket_status_changes` | One row per status change. `from_status` is NULL for the first. |
| `ticket_assignment_changes` | One row per assignee change. |
| `ticket_asset_changes` | One row per affected-asset change. |
| `ticket_field_changes` | One row per edit of a simple field: severity, problematic flag, or title. |
| `ticket_watchers` | Who gets email about comments and status changes. Each row has either `user_id` (cross-schema) or a bare `email`. |

### Notifications and webhooks

| Table | Purpose |
|---|---|
| `notification_channels` | A reusable Slack, email, or webhook destination. `config_encrypted` (Fernet) holds the recipients, Slack URL, or webhook reference. `message_template` and `subject_template` support `{{placeholder}}` substitution. |
| `webhook_configs` | One outbound webhook: URL, method, headers, payload template, timeout, success codes, `alert_on_failure`. `kind` is `generic` or `chat_completions`; the second adds `chat_model`, `chat_system_prompt`, and `chat_memory_document_id`. Used by rule actions, document refresh, and escalation. |

### Documents

| Table | Purpose |
|---|---|
| `documents` | A `DOC-000123` record. `storage_key` points into the active storage backend. Webhook refresh: `webhook_id`, `alert_on_change`, `last_refreshed_at`, `webhook_response_is_json`, `webhook_json_path`, `refresh_on_view`. Ownership: `owner_user_id` (cross-schema, reassignable), separate from `uploaded_by`. Review and acknowledgment: `next_review_at`, `ack_required_group_id` or `ack_required_user_id`, `ack_requested_at`. Visibility flags: `is_shareable` (Trust Center), `show_on_landing_page` (Home), `pin_to_portal` (highlighted on the portal). `tags` is a `text[]`. `search_vector` works as on `tickets`. |
| `document_acknowledgments` | One row per document and user who confirmed reading it, updated in place so `acknowledged_at` is always the latest. Deleted with the document. |
| `document_links` | Links a document to an asset or ticket (`linked_type`, `linked_id`), checked by the app. |

### Service Catalog

| Table | Purpose |
|---|---|
| `service_catalog_items` | A requestable service: `ticket_type` and `default_severity` for the ticket it creates, `payload_format` (`json` or `kv`) for how answers go into the description, optional `approval_flow_id`. |
| `service_catalog_fields` | Up to 10 questions per item. `source_mode` (`content`, `regex`, `jsonpath`, or NULL) with `source_document_id` and `source_expression` fills a field's options or default from a document. |

### Platform Response Rules

| Table | Purpose |
|---|---|
| `platform_event_rules` | Reacts to a ticket or document event (`trigger_event`) when `pattern` matches `match_field`. Every matching rule fires. |
| `platform_event_actions` | One action per row. `action_type`: `notify_slack`, `notify_email`, `webhook`, `invoke_chat_completion`, `attach_document`, `attach_asset`, `mark_problematic`, `analyze_root_cause`, `add_watcher`. `config` is JSONB shaped by type. |
| `platform_event_triggers` | Log of each firing, for a ticket (`ticket_id`) or a document (`document_id`), with a readable `summary` of each action's result. `rule_name` is copied, and `rule_id` becomes NULL if the rule is deleted, so the log survives. |

### Calendar

| Table | Purpose |
|---|---|
| `calendar_entries` | One-off or recurring entries. `recurrence` is `daily`, `weekly`, `monthly`, `quarterly`, `biannual`, `annual`, or NULL. Occurrences are computed on the fly (`rain.modules.calendar.recurrence`), never stored. `emit_syslog_event` and `event_program` turn an occurrence into a syslog event. `document_id` links a document. `policy_ref` (JSON) can refresh that document or run a saved export. `last_fired_date` keeps the sweep from firing twice. |

### Audit

| Table | Purpose |
|---|---|
| `audit_log` | Per-tenant change history for assets. |

## Migration history

`alembic -n tenant history` (or `-n control`), run from `backend/`,
shows the same list. The two chains number independently.

### Tenant schema

| # | Change |
|---|---|
| 0001 | Initial asset registry: `asset_types`, `custom_fields`, `assets`, `asset_field_values`, `export_profiles`. |
| 0002 | Ticketing: `syslog_events`, `ticket_rules`, `tickets`, `ticket_comments`, `notification_channels`. |
| 0003 | Documents: `documents`, `document_links`. |
| 0004 | Platform Response Rules: `platform_event_rules`, `platform_event_actions`, `platform_event_triggers`. |
| 0005 | `ticket_statuses`, seeded with the former fixed statuses. |
| 0006 | Drop `notification_channels.notify_on_incident` and `notify_on_vulnerability`. |
| 0007 | `ticket_status_changes`. |
| 0008 | `calendar_entries`. |
| 0009 | `documents.updated_at`. |
| 0010 | `correlation_rules` and their state, later merged into `ticket_rules` (0038). |
| 0011 | `ticket_assignment_changes`. |
| 0012 | `ticket_asset_changes`. |
| 0013 | Groups and approvals: `groups`, `approval_flows`, `approval_flow_steps`, `change_approvals`, `change_approval_decisions`. |
| 0014 | Change ticket number sequence. |
| 0015 | `groups.source` and `ldap_dn`. |
| 0016 | `tickets.is_chronic`, renamed in 0027. |
| 0017 | `ticket_field_changes`. |
| 0018 | `export_profiles.scope`. |
| 0019 | `tickets.start_date` and `end_date` become timestamps. |
| 0020 | `webhook_configs`. |
| 0021 | `webhook_configs.alert_on_failure`. |
| 0022 | Drop the unused cloud-sync tables. |
| 0023 | Search: `search_vector` columns and GIN indexes on `tickets` and `documents`. |
| 0024 | Notification message and subject templates. |
| 0025 | `assets.ci_number`. |
| 0026 | `tickets.reported_anonymously`. |
| 0027 | Rename `tickets.is_chronic` to `is_problematic`. |
| 0028 | `ticket_watchers`. |
| 0029 | ML anomaly rule type for correlation rules. |
| 0030 | `ticket_watchers.email`, for watchers without an account. |
| 0031 | `syslog_events.event_format`. |
| 0032 | Service Catalog: `service_catalog_items`, `service_catalog_fields`. |
| 0033 | `approval_flows.notify_syslog_on_approval`. |
| 0034 | Widen `tickets.title` to 500 characters. |
| 0035 | `ticket_rules.combine_by_title`. |
| 0036 | `documents.webhook_response_is_json` and `webhook_json_path`. |
| 0037 | Ticket custom fields: `custom_fields.scope` and `ticket_field_values`. |
| 0038 | Merge correlation rules into `ticket_rules`. |
| 0039 | `documents.tags`. |
| 0040 | `calendar_entries.document_id`. |
| 0041 | `ticket_rules.ml_algorithm` and per-feature statistics. |
| 0042 | `documents.is_shareable`. |
| 0043 | `ticket_rules.ml_sidecar_enabled`. |
| 0044 | `ticket_rules.approval_flow_id`. |
| 0045 | `documents.show_on_landing_page`. |
| 0046 | `documents.refresh_on_view`. |
| 0047 | `documents.owner_user_id`. |
| 0048 | `documents.next_review_at` and `document_acknowledgments`. |
| 0049 | Required acknowledgments on `documents`; `platform_event_triggers` gains `document_id`. |
| 0050 | `tickets.external_finding_key`. |
| 0051 | `webhook_configs.kind` and the Chat Completions columns. |
| 0052 | `custom_fields.ticket_type`, to limit a ticket field to one ticket type. |
| 0053 | `export_profiles.jq_document_id`. |
| 0054 | Export profile destination columns (write to a document). |
| 0055 | `documents.pin_to_portal`. |
| 0056 | `export_recipes` and `export_recipe_steps`. |
| 0057 | Export recipe destination columns. |
| 0058 | Ticket repeat counters, and indexes on ticket type with title and with status. |

### `control` schema

| # | Change |
|---|---|
| 0001 | Initial schema: `tenants`, `roles`, `users`, `sessions`, `global_config`, `auth_providers`, `syslog_source_map`, `audit_log`. |
| 0002 | `syslog_source_map` routing columns. |
| 0003 | LDAP provider: encrypted settings and sync bookkeeping. |
| 0004 | `syslog_source_map.action` (`route` or `discard`). |
| 0005 | Remove the unused OIDC provider row. SAML is the SSO option. |
| 0006 | No-op (formerly enabled the `vector` extension). |
| 0007 | `client_admin` role. |
| 0008 | `password_reset_tokens`. |
| 0009 | `branding_assets`. |
| 0010 | `users.last_login_at`. |
| 0011 | Remove the unused pgvector `embedding` columns and the `vector` extension. |

## Conventions for new tables

- **Primary keys** are integer autoincrement. No UUIDs.
- **Timestamps** use `DateTime(timezone=True)` with
  `server_default=func.now()`. An `updated_at` that should update on
  every write also sets `onupdate=func.now()`.
- **Allowed values are strings checked by the app.** Columns such as
  `tickets.status`, `tickets.ticket_type`, and
  `platform_event_actions.action_type` are plain `String`. A Postgres
  `ENUM` would need a migration for every new value. The allowed sets
  live in each module's `schemas.py`.
- **Custom fields are entity-attribute-value.** Definitions live in
  `custom_fields` and values in `asset_field_values` or
  `ticket_field_values`, so tenants can add fields with no migration.
- **Each kind of ticket history gets its own table**, so the activity
  feed can render each kind (a status pill, an assignee name) without
  parsing a generic diff.
- **Cross-schema references are plain integers.** Check them in the
  application when you add one.
- **Generated columns** (`search_vector`) need
  `server_default=FetchedValue()` in the model, or inserts fail.
