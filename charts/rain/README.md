# rain

A Helm chart for [RAIN](../../README.md). It offers the same deployment
shapes as `docker-compose.yml` and `docker-compose.minimal.yml`; the
[architecture doc](../../docs/architecture.md#deployment-shapes)
describes them.

Build and push the image first:

```sh
docker build -t <your-registry>/rain-app:latest ./backend
docker push <your-registry>/rain-app:latest
```

One image runs both the `app` and `worker` workloads with different
commands, as in Docker Compose.

## Default deployment

Two workloads with an external Postgres:

```sh
helm install rain ./charts/rain \
  --set appSecretKey=$(openssl rand -base64 48) \
  --set image.repository=<your-registry>/rain-app \
  --set ingress.host=rain.example.com \
  --set database.url=postgresql://user:password@your-db-host:5432/rain
```

For evaluation, bundle a single-replica Postgres instead (see the
`database.embedded` comment in `values.yaml`):

```sh
helm install rain ./charts/rain \
  --set appSecretKey=$(openssl rand -base64 48) \
  --set image.repository=<your-registry>/rain-app \
  --set ingress.host=rain.example.com \
  --set database.embedded.enabled=true \
  --set database.embedded.password=$(openssl rand -base64 24)
```

This creates:

- an `app` Deployment
- a `worker` Deployment (syslog listener, rule engine, notifications,
  calendar sweep, LDAP sync)
- a PVC for document storage
- an Ingress

Point your syslog-ng destination at the `<release>-rain-syslog` Service's
external address, shown by `kubectl get svc` and in the post-install
notes.

The first visit opens the setup wizard, which asks for a one-time
token from the app's log:

```sh
kubectl logs deploy/<release>-rain-app | grep setup
```

## Minimal mode

One workload, external Postgres, and S3 storage:

```sh
helm install rain ./charts/rain -f charts/rain/values-minimal.yaml \
  --set image.repository=<your-registry>/rain-app \
  --set appSecretKey=$(openssl rand -base64 48) \
  --set database.url=postgresql://user:password@your-rds-endpoint:5432/rain \
  --set storage.s3.bucket=my-rain-documents \
  --set storage.s3.region=us-east-1
```

The worker runs inside the `app` Deployment (`worker.embedded: true`,
which sets `EMBED_WORKER=true`), with no bundled Postgres, PVC, or
Ingress. See the comments in `values-minimal.yaml`.

## Values

`values.yaml` lists every value with comments. The main ones:

| Key | What it does |
|---|---|
| `appSecretKey` | Required. Signs session cookies and encrypts stored config. |
| `database.url` | External Postgres DSN. Takes priority over `database.embedded.*`. |
| `database.embedded.enabled` | Bundles a single-replica Postgres for evaluation. |
| `storage.s3.enabled` / `storage.s3.bucket` | Stores documents in S3 or an S3-compatible service. |
| `storage.persistence.enabled` | PVC for local document storage, used when S3 is off. |
| `worker.embedded` | Runs the worker inside the `app` Deployment. |
| `syslog.tls.enabled` / `syslog.tls.secretName` | Syslog over TLS (RFC 5425) on `syslog.tls.port` (default 6514). `secretName` names a `kubernetes.io/tls` Secret. |
| `syslog.tls.clientCaSecretName` | Optional Secret with a `ca.crt` key. Senders must then present a client certificate that chains to it. |
| `ingress.enabled` / `ingress.host` | HTTP entry point. Turn it off when something else in the cluster terminates TLS for RAIN. |

## Testing status

The chart tracks the settings in `backend/src/rain/settings.py` and
`docker-compose.yml`. It's checked with `helm lint` and `helm template`
across the default shape, external Postgres with S3 (static keys and
IAM roles), and minimal mode. It
hasn't yet been installed on a live cluster, so render it before your
first install:

```sh
helm template rain ./charts/rain --set appSecretKey=x --set database.url=postgresql://u:p@h:5432/rain
helm lint ./charts/rain
```
