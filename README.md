# Travel Notes API

[![CI/CD](https://github.com/Noman21-jubari/travel-notes-api/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/Noman21-jubari/travel-notes-api/actions/workflows/ci-cd.yml)

A small Flask API for saving travel notes, built for the ESOF401 Software Deployment &
Maintenance final project. It is packaged with Docker, tested and built by GitHub Actions,
monitored with Prometheus and Grafana, and its logs are collected with Grafana Alloy and Loki.

## Architecture

![Architecture diagram](docs/architecture.png)

The diagram source (Mermaid) and a description of the code, metrics and logs flows are in
[docs/architecture.md](docs/architecture.md).

## Tools

| Phase | Tool | Role |
|---|---|---|
| Packaging | Docker + Docker Compose | Builds the app image and starts the app with all tools |
| CI/CD | GitHub Actions | build → test → package → smoke test → push image to GHCR |
| Monitoring | Prometheus + Grafana | Scrapes `/metrics`, alert rules, dashboard |
| Logging (bonus) | Grafana Alloy + Loki | Collects the app's JSON logs, search and filter in Grafana |

## Endpoints

| Method | Path | Description | Log level |
|---|---|---|---|
| GET | `/notes` | List all notes | INFO |
| POST | `/notes` | Add a note: `{"city": "...", "note": "..."}` | INFO (WARNING + 400 if a field is missing) |
| GET | `/notes/<id>` | Get one note | INFO (WARNING + 404 if not found) |
| GET | `/simulate-error` | Return a deliberate 500 error (for the demo) | ERROR |
| GET | `/health` | Application status with student name and ID | – |
| GET | `/metrics` | Prometheus metrics | – |

## Run with Docker Compose

Requirements: Docker Desktop (or Docker Engine) with Docker Compose.

```powershell
git clone https://github.com/Noman21-jubari/travel-notes-api.git
cd travel-notes-api
copy .env.example .env      # Linux/macOS: cp .env.example .env
# edit .env: set STUDENT_NAME, STUDENT_ID and GRAFANA_ADMIN_PASSWORD
docker compose up -d --build
docker compose ps           # all 5 services should be "Up", the app "(healthy)"
```

Stop everything with `docker compose down` (add `-v` to also delete the stored data).

## URLs

| Service | URL | Notes |
|---|---|---|
| API | http://localhost:5000/health | Returns status, student name and ID |
| Grafana | http://localhost:3000 | Dashboard: *Dashboards → Travel Notes API*; logs: *Explore → Loki* |
| Prometheus | http://localhost:9090 | Targets: `/targets`, alerts: `/alerts` |
| Loki | http://localhost:3100/ready | API only (no UI), shows `ready`; query logs from Grafana |
| Alloy | http://localhost:12345 | Alloy UI showing the log pipeline |

### Grafana login

- User: `admin` (`GRAFANA_ADMIN_USER` in `.env`)
- Password: the value of `GRAFANA_ADMIN_PASSWORD` in `.env` (`change-me` in `.env.example`)

The password is applied only when Grafana starts for the first time. To change it later,
run `docker compose down -v` (this deletes the Grafana data volume) and start again.

The Prometheus and Loki datasources and the dashboard are provisioned automatically from
`monitoring/grafana/`, so nothing has to be set up by hand.

## Generate traffic

The script sends normal requests and some errors so that the dashboard, the alerts and the
logs have data. Run it in PowerShell from the project folder while the stack is running:

```powershell
.\scripts\generate_traffic.ps1                       # 120 seconds (default)
.\scripts\generate_traffic.ps1 -DurationSeconds 60   # shorter run
```

| Parameter | Default | Meaning |
|---|---|---|
| `-BaseUrl` | `http://localhost:5000` | API address |
| `-DurationSeconds` | `120` | How long to send requests |
| `-ErrorEvery` | `2` | Call `/simulate-error` every Nth round |

Each round sends `GET /notes`, `POST /notes` and `GET /notes/1`; every 3rd round also a
`POST` with a missing field (400) and `GET /notes/99999` (404); every 2nd round
`GET /simulate-error` (500). At the end it prints the responses by status code, for example:

```
Done after 112 rounds. Responses by status code:
  200: 224
  201: 112
  400: 37
  404: 37
  500: 56
```

About 12% of the responses are 5xx, so the `HighErrorRate` alert (> 5% for 1 minute) fires.

## Monitoring and alerts

- Prometheus scrapes `app:5000/metrics` every 5 seconds (`monitoring/prometheus/prometheus.yml`).
- Alert rules (`monitoring/prometheus/alert.rules.yml`):
  - `HighErrorRate`: more than 5% of requests return 5xx for 1 minute.
  - `AppDown`: Prometheus cannot scrape the app for 30 seconds.
- Grafana dashboard panels: request rate by endpoint, p95 response time, 5xx error rate, app status.

Test the `AppDown` alert:

```powershell
docker compose stop app     # after ~35 s AppDown is FIRING on http://localhost:9090/alerts
docker compose start app    # the alert returns to inactive
```

## Logs (Loki)

The app writes one JSON object per log line (with `level`, `message`, `student_name`,
`student_id`). Alloy reads the logs of the `travel-notes-api` container, adds a `level`
label and sends them to Loki. In Grafana open *Explore*, choose *Loki*, switch to *Code*
and try:

```logql
{container="travel-notes-api"} |= "Simulated" | json
{container="travel-notes-api", level="WARNING"} | json
sum by (level) (count_over_time({container="travel-notes-api"}[1h]))
```

The first is a text search, the second filters by log level, the third counts the lines per
level (set *Options → Type* to *Instant* to see a table).

## Run the tests locally

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -v
```

## CI/CD

`.github/workflows/ci-cd.yml` runs on pushes and pull requests to `main` and manually
(`workflow_dispatch`): install dependencies → run pytest → build the Docker image → start the
container and check `/health` → push the image to
`ghcr.io/noman21-jubari/travel-notes-api` (only on `main`, using `GITHUB_TOKEN`).

## Project structure

```
app/                     Flask app, JSON logging, Prometheus metrics
tests/                   pytest tests
monitoring/prometheus/   prometheus.yml, alert.rules.yml
monitoring/grafana/      provisioning (datasources, dashboards) and dashboard JSON
monitoring/loki/         Loki configuration
monitoring/alloy/        Alloy configuration (log collection)
scripts/                 generate_traffic.ps1
docs/screenshots/        evidence screenshots
.github/workflows/       CI/CD pipeline
```
