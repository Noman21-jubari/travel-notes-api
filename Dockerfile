# Small official Python image, pinned to an exact version (no "latest")
FROM python:3.12.16-slim-trixie

# No .pyc files; send output straight to stdout without buffering (needed for live logs)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first, so Docker can reuse this layer when only code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy only the application code
COPY app/ ./app/

# Run as a normal user, not root (safer)
RUN useradd --create-home appuser
USER appuser

EXPOSE 5000

# Docker checks /health every 15s (python is used because curl is not in the slim image)
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health')" || exit 1

# 1 worker keeps all Prometheus metrics in one process; 4 threads handle parallel requests
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "app.main:app"]
