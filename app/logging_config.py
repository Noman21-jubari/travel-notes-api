"""JSON logging setup for the Travel Notes API."""
import json
import logging
import os
import sys
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    """Format every log record as one JSON line."""

    def format(self, record):
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "student_name": os.getenv("STUDENT_NAME", "unknown"),
            "student_id": os.getenv("STUDENT_ID", "unknown"),
        }
        # Optional extra fields, e.g. logger.info("...", extra={"fields": {"note_id": 1}})
        if hasattr(record, "fields"):
            log_entry.update(record.fields)
        # Add the stack trace when an exception is logged
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_entry)


def setup_logging():
    """Send all logs (INFO and above) to stdout as JSON."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root_logger = logging.getLogger()
    root_logger.handlers = [handler]
    root_logger.setLevel(logging.INFO)
