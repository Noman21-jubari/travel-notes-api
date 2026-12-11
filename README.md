# Travel Notes API

A small Flask API for saving travel notes, built for the ESOF401 Software Deployment &
Maintenance final project. It is packaged with Docker, tested and built by GitHub Actions,
and observed with Prometheus, Grafana and Loki.

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/notes` | List all notes |
| POST | `/notes` | Add a note: `{"city": "...", "note": "..."}` |
| GET | `/notes/<id>` | Get one note |
| GET | `/simulate-error` | Return a deliberate 500 error (for the demo) |
| GET | `/health` | Application status |
| GET | `/metrics` | Prometheus metrics |

## Run with Docker Compose

1. Copy `.env.example` to `.env` and set `STUDENT_NAME` and `STUDENT_ID`.
2. Run `docker compose up -d --build`.
3. Open http://localhost:5000/health.

## Run the tests

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -v
```

> Full documentation (monitoring, logging, architecture) will be added as the project grows.
