# Configuration files explained

This document explains the key lines of each configuration file and why they were chosen.

## 1. Packaging: Docker and Docker Compose

### Dockerfile

| Line | What it does and why |
|---|---|
| `FROM python:3.12.16-slim-trixie` | Official Python image. `slim` leaves out compilers and docs, so the image is smaller. The exact version is pinned (no `latest`), so every build uses the same Python 3.12 as the local venv and the CI runner. |
| `ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1` | No `.pyc` files inside the container. Unbuffered output sends each log line to stdout immediately, so `docker logs`, Alloy and Loki see logs in real time. |
| `WORKDIR /app` | All following commands run in `/app`; the folder is created if it does not exist. |
| `COPY requirements.txt .` then `RUN pip install --no-cache-dir -r requirements.txt` | Dependencies are installed **before** the code is copied. Docker caches this layer, so when only the code changes the slow `pip install` step is reused. `--no-cache-dir` keeps pip's download cache out of the image. |
| `COPY app/ ./app/` | Copies only the application code, not tests, docs or local files. |
| `RUN useradd --create-home appuser` / `USER appuser` | The app runs as a normal user, not root. If the app were compromised, the attacker would have fewer rights inside the container. |
| `EXPOSE 5000` | Documents the port the app listens on (the real port mapping is in `docker-compose.yml`). |
| `HEALTHCHECK --interval=15s --timeout=3s --retries=3 CMD python -c "...urlopen('http://127.0.0.1:5000/health')" \|\| exit 1` | Docker calls `/health` every 15 s; after 3 failures the container is marked `unhealthy`. Python is used because the slim image has no `curl`. `\|\| exit 1` makes any failure return exit code 1, which Docker reads as "unhealthy". |
| `CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "app.main:app"]` | Gunicorn is a production WSGI server (Flask's built-in server is for development only). `0.0.0.0` accepts connections from outside the container. **One worker** because `prometheus_client` keeps metrics in the memory of one process: with several workers each would have its own counters and Prometheus would see a different worker on each scrape. **4 threads** still allow parallel requests. `app.main:app` = the `app` object in `app/main.py`. |

### .dockerignore

| Line | What it does and why |
|---|---|
| `.venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/` | The Windows virtual environment and caches are not sent to the Docker build; the image installs its own Linux packages. |
| `.git/` | Git history is not needed in the image and makes the build context large. |
| `.env` | Personal values must never be copied into an image (images can be pushed to a public registry). The values are passed at run time instead. |
| `_private/`, `tests/`, `docs/` | Not needed to run the app; keeps the build context small and fast. |

### docker-compose.yml

| Line | What it does and why |
|---|---|
| `build: .` + `image: travel-notes-api:local` | Compose builds the image from the `Dockerfile` in this folder and gives it a local tag. |
| `container_name: travel-notes-api` | A fixed container name. Alloy uses this name to pick the app's logs (and Loki shows it as the `container` label). |
| `ports: - "5000:5000"` | `host:container`. Makes the API reachable at `localhost:5000`. The same pattern exposes Grafana (3000), Prometheus (9090), Loki (3100) and Alloy (12345). |
| `STUDENT_NAME: ${STUDENT_NAME:-unknown}` | Reads the value from `.env`; if it is missing, `unknown` is used so the stack still starts. Secrets and personal values stay out of Git. |
| `restart: unless-stopped` | Docker restarts a crashed container automatically, but not one stopped on purpose (`docker compose stop app`, used for the AppDown test). |
| `./monitoring/prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro` | Bind mount: the config file from the repo is used inside the container. `:ro` = read-only, the container cannot change it. |
| `prometheus-data:/prometheus` (and `grafana-data`, `loki-data`) | Named volumes keep metrics, Grafana settings and logs when containers are recreated. `docker compose down -v` deletes them. |
| `GF_SECURITY_ADMIN_USER` / `GF_SECURITY_ADMIN_PASSWORD` | Grafana reads settings from `GF_*` environment variables. The admin login comes from `.env`, not from the repo. |
| `./monitoring/grafana/provisioning:/etc/grafana/provisioning:ro` | Grafana loads the datasources and dashboard from these files at start-up, so nothing is clicked by hand and `docker compose up` gives the same result on any machine. |
| `command: -config.file=/etc/loki/loki-config.yml` | Starts Loki with our own config file instead of the image default. |
| `/var/run/docker.sock:/var/run/docker.sock:ro` (Alloy) | Gives Alloy read access to the Docker API, so it can find containers and read their logs. Read-only limits what it can do. |
| `run --server.http.listen-addr=0.0.0.0:12345 ...` (Alloy) | Starts Alloy with our config and opens its web UI on all interfaces, so it is reachable from the host. |
| `depends_on` | Start order only (for example Prometheus after the app, Grafana after Prometheus and Loki). It does not wait until a service is ready. |
| *(no `networks:` section)* | Compose creates one default network for the project. Services reach each other by service name: `app:5000`, `prometheus:9090`, `loki:3100`. |

## 2. CI/CD: GitHub Actions (`.github/workflows/ci-cd.yml`)

| Line | What it does and why |
|---|---|
| `on: push` / `pull_request` (branches `[main]`) / `workflow_dispatch` | The pipeline runs on every push to `main`, on every pull request into `main` (so a change is tested before it is merged), and manually with the "Run workflow" button. |
| `permissions: contents: read` | By default the automatic `GITHUB_TOKEN` only gets read access to the code (least privilege). |
| `jobs: build-and-test:` / `package:` | Two jobs. Each job runs on a fresh virtual machine. |
| `runs-on: ubuntu-24.04` | A pinned runner image instead of `ubuntu-latest`, so the environment does not change without notice. |
| `uses: actions/checkout@v7` | Downloads the repository code into the runner. |
| `uses: actions/setup-python@v7` with `python-version: "3.12"`, `cache: pip` | Installs Python 3.12 (same version as the venv and the Docker image). `cache: pip` stores downloaded packages between runs, so later runs are faster. |
| `run: pip install -r requirements.txt` | **Build** stage: installs the dependencies. If a package cannot be installed, the pipeline stops here. |
| `run: pytest -v` | **Test** stage: runs the automated tests. A failing test returns a non-zero exit code and the pipeline fails, so broken code is never packaged. |
| `needs: build-and-test` | The `package` job starts only if the build and test job succeeded. This creates the order build → test → package. |
| `permissions: contents: read, packages: write` (package job) | Only this job may write packages, because it pushes the image to GHCR. |
| `echo "IMAGE=ghcr.io/${GITHUB_REPOSITORY,,}" >> "$GITHUB_ENV"` | `GITHUB_REPOSITORY` is `Noman21-jubari/travel-notes-api`; `,,` is Bash syntax for lower case, because GHCR rejects upper-case image names. Writing to `$GITHUB_ENV` makes `IMAGE` available in the next steps. |
| `docker build -t "$IMAGE:${{ github.sha }}" .` | **Package** stage: builds the image with the same `Dockerfile` as locally. The tag is the commit SHA, so every image can be traced back to the exact commit. |
| `docker run -d --name smoke -p 5000:5000 -e STUDENT_NAME="${{ vars.STUDENT_NAME }}" ...` | **Smoke test**: starts the new image. `vars.*` are repository variables (set in GitHub settings, not in the code), so `/health` shows the real name and ID. |
| `for i in $(seq 1 15); do if curl -fsS http://127.0.0.1:5000/health; ... exit 0; fi; sleep 2; done` | Tries `/health` up to 15 times, 2 s apart (gunicorn needs a moment to start). `curl -f` fails on an HTTP error. On success the step ends with `exit 0`; after 15 failures it prints the container logs and fails the pipeline. |
| `if: github.ref == 'refs/heads/main'` | Login and push run only on the `main` branch, not for pull requests, so unreviewed code is never published. |
| `echo "${{ secrets.GITHUB_TOKEN }}" \| docker login ghcr.io -u "${{ github.actor }}" --password-stdin` | Logs in to GHCR with the token GitHub creates for each run; no personal password is stored in the repo. `--password-stdin` keeps the token out of the command line and the logs. |
| `docker tag "$IMAGE:${{ github.sha }}" "$IMAGE:main"` + two `docker push` | Pushes the image twice: the SHA tag (exact, never changes) and `main` (always points to the newest build of `main`). |

## 3. Monitoring: Prometheus and Grafana

### monitoring/prometheus/prometheus.yml

| Line | What it does and why |
|---|---|
| `scrape_interval: 5s` | Prometheus pulls `/metrics` every 5 s (default is 1 min). Short enough to see changes live in the demo. |
| `evaluation_interval: 5s` | Alert rules are checked every 5 s. |
| `rule_files: - /etc/prometheus/alert.rules.yml` | Loads the alert rules (the file is mounted by Compose). |
| `job_name: travel-notes-api` | Name of the scrape job; it becomes the `job` label used in queries and in the `AppDown` rule. |
| `targets: ["app:5000"]`, `metrics_path: /metrics` | The app's Compose service name and port; Docker's DNS resolves `app` inside the Compose network. |

### monitoring/prometheus/alert.rules.yml

| Line | What it does and why |
|---|---|
| `HighErrorRate` expr: `sum(rate(http_requests_total{status=~"5.."}[1m])) / sum(rate(http_requests_total[1m])) > 0.05` | Share of requests with a 5xx status during the last minute. `status=~"5.."` is a regular expression for every 5xx code. Fires when more than 5% of requests fail. |
| `for: 1m` | The condition must stay true for 1 minute (state *Pending*) before the alert *fires*, so one short spike does not raise an alarm. |
| `AppDown` expr: `up{job="travel-notes-api"} == 0`, `for: 30s` | `up` is created by Prometheus itself: 1 if the last scrape worked, 0 if not. Detects a stopped app, which `HighErrorRate` cannot (no requests means no error rate). |
| `labels: severity` / `annotations: summary, description` | Severity for routing/sorting alerts; human-readable text shown on the Alerts page. `{{ $value \| humanizePercentage }}` prints the current error rate. |

### Grafana provisioning

| File / line | What it does and why |
|---|---|
| `datasources.yml`: `url: http://prometheus:9090`, `uid: prometheus`, `isDefault: true` | Adds Prometheus as the default datasource at start-up. The fixed `uid` lets the dashboard JSON refer to it. |
| `datasources.yml`: `url: http://loki:3100`, `uid: loki` | Adds Loki for log queries in Explore. |
| `access: proxy` | The Grafana server (inside the Compose network) sends the queries, not the browser, so service names like `prometheus` work. |
| `dashboards.yml`: `type: file`, `path: /etc/grafana/dashboards` | Grafana loads every dashboard JSON from this folder at start-up. |

### monitoring/grafana/dashboards/travel-notes.json (panels)

| Panel | Query | Meaning |
|---|---|---|
| Request rate (req/s) by endpoint | `sum by (endpoint) (rate(http_requests_total[1m]))` | Requests per second, one line per endpoint. |
| p95 response time | `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[1m])))` | 95% of requests were faster than this value, calculated from the latency histogram buckets (`le` = "less or equal" bucket bound). |
| Error rate (5xx %) | same ratio as `HighErrorRate` | Percentage of failed requests, with a 5% threshold line. |
| App status | `up{job="travel-notes-api"}` | Stat panel: 1 = UP (green), 0 = DOWN (red). |

The dashboard title contains the student name and ID, and `refresh: 5s` updates it automatically.

## 4. Logging: Loki and Grafana Alloy

### monitoring/loki/loki-config.yml

| Line | What it does and why |
|---|---|
| `auth_enabled: false` | Single-tenant mode: no tenant ID is needed. Fine for a local demo. |
| `http_listen_port: 3100` | Port for pushing and querying logs. |
| `storage: filesystem` (`/loki/chunks`, `/loki/rules`) | Logs are stored on local disk in the `loki-data` volume; no cloud storage needed. |
| `replication_factor: 1`, `kvstore: store: inmemory` | One single Loki instance, no cluster. |
| `schema_config`: `store: tsdb`, `schema: v13`, `period: 24h` | The current recommended index format; a new index file each day. |
| `analytics: reporting_enabled: false` | Do not send usage statistics to Grafana Labs. |

### monitoring/alloy/config.alloy

| Block | What it does and why |
|---|---|
| `discovery.docker "containers"` (`host = "unix:///var/run/docker.sock"`) | Lists the running containers through the Docker socket. |
| `discovery.relabel "app"`: `regex = "/travel-notes-api"`, `action = "keep"` | Keeps only the app container, so the logs of Prometheus, Grafana, etc. are not collected. |
| second `rule`: `regex = "/(.*)"`, `target_label = "container"` | Removes the leading `/` from the Docker name and stores it as the `container` label. |
| `loki.source.docker "app"` | Reads the logs of the kept containers and forwards them. |
| `loki.process "app"`: `stage.json { expressions = { level = "level" } }` | Parses each line as JSON and extracts the `level` field. |
| `stage.labels { values = { level = "" } }` | Turns `level` into a Loki label, so `{level="WARNING"}` filters by index (fast). Only `level` becomes a label: it has few values (INFO/WARNING/ERROR); high-cardinality fields like the note text stay inside the line. |
| `loki.write "local"`: `url = "http://loki:3100/loki/api/v1/push"` | Pushes the processed lines to Loki. |
