"""Travel Notes API: a small Flask app for the ESOF401 final assignment."""
import logging
import os
import threading

from flask import Flask, Response, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.logging_config import setup_logging
from app.metrics import register_metrics

setup_logging()
logger = logging.getLogger("travel_notes")

app = Flask(__name__)
register_metrics(app)

# In-memory storage (no database): notes are lost when the app restarts.
notes = []
notes_lock = threading.Lock()  # gunicorn threads may add notes at the same time


@app.get("/health")
def health():
    """Status check used by Docker, the CI smoke test and humans."""
    return jsonify(
        status="ok",
        student_name=os.getenv("STUDENT_NAME", "unknown"),
        student_id=os.getenv("STUDENT_ID", "unknown"),
    )


@app.get("/notes")
def list_notes():
    logger.info("Listed notes", extra={"fields": {"count": len(notes)}})
    return jsonify(notes)


@app.post("/notes")
def create_note():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    missing = [field for field in ("city", "note") if not data.get(field)]
    if missing:
        logger.warning("Note rejected: missing fields", extra={"fields": {"missing": missing}})
        return jsonify(error=f"Missing required fields: {', '.join(missing)}"), 400

    with notes_lock:
        note = {"id": len(notes) + 1, "city": data["city"], "note": data["note"]}
        notes.append(note)
    logger.info("Note created", extra={"fields": {"note_id": note["id"], "city": note["city"]}})
    return jsonify(note), 201


@app.get("/notes/<int:note_id>")
def get_note(note_id):
    for note in notes:
        if note["id"] == note_id:
            logger.info("Note retrieved", extra={"fields": {"note_id": note_id}})
            return jsonify(note)
    logger.warning("Note not found", extra={"fields": {"note_id": note_id}})
    return jsonify(error=f"Note {note_id} not found"), 404


@app.get("/simulate-error")
def simulate_error():
    """Fail on purpose so the demo shows errors in logs, metrics and alerts."""
    try:
        raise RuntimeError("Simulated failure for the demo")
    except RuntimeError:
        logger.error("Simulated internal error", exc_info=True)
        return jsonify(error="Simulated internal error"), 500


@app.get("/metrics")
def metrics():
    """Expose all metrics in the Prometheus text format."""
    return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)
