"""Prometheus metrics for the Travel Notes API."""
import time

from flask import g, request
from prometheus_client import Counter, Histogram

# How many requests, split by method, endpoint and HTTP status code
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total number of HTTP requests",
    ["method", "endpoint", "status"],
)

# How long requests take, in seconds (used for p95 latency)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint"],
)


def register_metrics(app):
    """Measure every request with Flask before/after hooks."""

    @app.before_request
    def start_timer():
        g.start_time = time.perf_counter()

    @app.after_request
    def record_metrics(response):
        # Do not count Prometheus' own scrapes of /metrics
        if request.path == "/metrics":
            return response
        # Use the route pattern (/notes/<int:note_id>), not the real URL (/notes/7)
        endpoint = request.url_rule.rule if request.url_rule else "unknown"
        latency = time.perf_counter() - g.start_time
        REQUEST_COUNT.labels(request.method, endpoint, response.status_code).inc()
        REQUEST_LATENCY.labels(request.method, endpoint).observe(latency)
        return response
