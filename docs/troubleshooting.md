# Troubleshooting

Problems people have hit deploying and running RAIN, and how to fix
them. For pitfalls when changing the code, see the
[pitfalls section of the code layout doc](code-layout.md#pitfalls).

## Getting more detail

Set `DEBUG=true` in `.env` and restart. Error pages then include the
full traceback. Turn it off again afterwards: tracebacks expose source
paths, local variables, and SQL. Use it on a local machine only.

Container logs are the other source:

```sh
docker compose logs -f app worker
```

## Startup

**Caddy starts even though `WEB_FRONTEND=false`.** Compose decides which
containers run from `COMPOSE_PROFILES`, and never reads `WEB_FRONTEND`.
If `COMPOSE_PROFILES` still lists `web-frontend`, Caddy starts and then
fails to get a certificate. Remove `web-frontend` from
`COMPOSE_PROFILES`. Rerunning `bootstrap` sets both together.

**The app ignores my external database with `docker run`.** Compose
turns `POSTGRES_URL` into `DATABASE_URL`. A plain
`docker run --env-file .env` skips Compose, but the app also reads
`POSTGRES_URL` directly when `DATABASE_URL` isn't set. If it still
connects to `localhost`, check that `DATABASE_URL` isn't set to
something else in your environment. An explicit `DATABASE_URL` always
wins.

**`port is already allocated`.** Another RAIN instance, often this
repo's own Compose stack, is holding `APP_PORT`, `SYSLOG_PORT`, or
`SYSLOG_TLS_PORT`. Stop it, or change the ports in `.env`. Publishing
the same port for TCP and UDP in one container is fine.

**The worker exits at startup mentioning a certificate.** A
`SYSLOG_TLS_*` file is missing, unreadable, or invalid. The container
runs as the unprivileged `rain` user, so check file permissions on the
mounted certificate folder. Both `SYSLOG_TLS_CERT_FILE` and
`SYSLOG_TLS_KEY_FILE` must be set together.

**An S3 endpoint fails with `Invalid endpoint`.** RAIN adds `https://`
when `S3_ENDPOINT_URL` has no scheme. For MinIO without TLS, set
`http://` explicitly.

## Syslog intake

**I sent a test message and nothing appeared.** Check, in order:

1. The worker log. `no syslog_source_map rule matched host=...` means
   the event arrived but no routing rule sends it to a tenant. Add a
   rule, or a catch-all, under Admin > Syslog Sources.
2. That the sender targets the right port: `SYSLOG_PORT` (default 5514)
   for UDP and TCP, `SYSLOG_TLS_PORT` (default 6514) for TLS.
3. For plain TCP, that each message ends with a newline. Octet-counted
   framing works only on the TLS port.
4. For TLS with client certificates, that the sender's certificate
   chains to `SYSLOG_TLS_CLIENT_CA_FILE`. Rejected handshakes show up
   in the worker log.

**The worker log says `syslog queue full ... dropping udp events`.**
Events arrive faster than the workers store them. Raise
`SYSLOG_WORKERS` (and `DB_POOL_SIZE` to match) or `SYSLOG_QUEUE_SIZE`,
or move the sender to TCP or TLS, which slow down instead of losing
events. `curl http://<worker>:9102/metrics` shows the queue depth and
drop counters, and the worker log prints a summary once a minute.

**Old events disappear.** That's the retention sweep. Events are kept
for the tenant's `event_retention_hours` (default 12), except events
that became tickets or were quoted in a ticket comment. Repeats folded
into a ticket without a comment of their own count toward its repeat
total and then age out.

## Sign-in

**There's no "Forgot password?" link.** The link appears only when an
SMTP relay is configured (Admin > SMTP Relay), and reset only works for
local accounts. LDAP and SAML users reset their password in the
directory or IdP. An admin can also set a password under Admin > Users.

**A SAML user lands with the wrong role, then gets "Not permitted".**
The IdP's role attribute value didn't match the admin value configured
on the SAML provider. The app log has a line for every accepted
assertion, showing the role attribute it received, and an `RBAC:` line
for each denied request.

## Exports and documents

**An export with a jq filter shows an error.** The filter failed to
compile or failed while running. The message says which. Test the
filter locally with `jq` against a plain JSON export of the same data.

**A webhook-refreshed document didn't change.** A failed webhook call
never overwrites the stored content. Open the document's Auto-update
tab to see the last refresh result. Webhooks to loopback and
link-local addresses (including cloud metadata endpoints) are always
blocked.
