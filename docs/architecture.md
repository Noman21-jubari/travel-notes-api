# Architecture

```mermaid
flowchart LR
    dev["Developer laptop<br/>VS Code + Git"]
    client["HTTP client<br/>generate_traffic.ps1 / curl"]
    browser["Web browser"]

    subgraph github["GitHub"]
        repo["Repository<br/>travel-notes-api"]
        subgraph actions["GitHub Actions: ci-cd.yml"]
            build["Build<br/>pip install"] --> test["Test<br/>pytest"] --> package["Package<br/>docker build"] --> smoke["Smoke test<br/>run container, curl /health"]
        end
        ghcr[("GHCR<br/>ghcr.io/noman21-jubari/<br/>travel-notes-api")]
    end

    subgraph compose["Docker Compose stack (docker compose up)"]
        app["app<br/>Flask + gunicorn :5000<br/>/notes /health /metrics"]
        docker[("Docker Engine<br/>container stdout logs")]
        prometheus["Prometheus :9090<br/>alert.rules.yml"]
        alloy["Grafana Alloy :12345"]
        loki[("Loki :3100")]
        grafana["Grafana :3000<br/>dashboard + Explore"]
    end

    %% Code flow
    dev -- "git push" --> repo
    repo -- "push / pull request / manual" --> build
    smoke -- "docker push (main only)" --> ghcr
    dev -- "docker compose up --build" --> compose

    %% Requests
    client -- "HTTP requests" --> app

    %% Metrics flow
    prometheus -- "scrape /metrics every 5 s" --> app
    grafana -- "PromQL queries" --> prometheus

    %% Logs flow
    app -- "JSON log lines (stdout)" --> docker
    alloy -- "read logs via docker.sock" --> docker
    alloy -- "push logs + level label" --> loki
    grafana -- "LogQL queries" --> loki

    browser -- "view dashboards, logs" --> grafana
    browser -- "targets, alerts" --> prometheus

    %% Colors: code flow = blue, metrics flow = orange, logs flow = green
    linkStyle 0,1,2,3,4,5,6 stroke:#1f6feb,stroke-width:2px
    linkStyle 8,9 stroke:#e8590c,stroke-width:2px
    linkStyle 10,11,12,13 stroke:#2f9e44,stroke-width:2px
```

Arrow colors: **blue** = code flow (CI/CD), **orange** = metrics flow, **green** = logs flow,
grey = user requests.

## Flows

- **Code flow:** the developer pushes to GitHub. GitHub Actions installs the dependencies
  (build), runs pytest (test), builds the Docker image (package), starts it and calls
  `/health` (smoke test), and on `main` pushes the image to GitHub Container Registry.
- **Metrics flow:** Prometheus *pulls* `/metrics` from the app every 5 seconds and checks
  the alert rules (`HighErrorRate`, `AppDown`). Grafana queries Prometheus with PromQL for
  the dashboard panels.
- **Logs flow:** the app writes one JSON line per log event to stdout; Docker stores it.
  Alloy finds the `travel-notes-api` container through the Docker socket, reads its logs,
  turns the `level` field into a label and *pushes* the lines to Loki. Grafana queries Loki
  with LogQL (search and filter by level).

All services run in one Docker Compose network and reach each other by service name
(`app:5000`, `prometheus:9090`, `loki:3100`).
