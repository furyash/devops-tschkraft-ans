# =============================================================================
# Multi-Stage Dockerfile - TechKraft Flask API
# Stage 1: Builder - install dependencies, compile C extensions, build wheels
# Stage 2: Runtime - minimal image with only pre-built wheels + app code
# =============================================================================

# ---------------------------------------------------------------------------
# Stage 1: Builder
# ---------------------------------------------------------------------------
FROM python:3.11-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

# Install build dependencies for C extensions
RUN apt-get update && \
    apt-get install -y --no-install-recommends build-essential gcc libffi-dev && \
    rm -rf /var/lib/apt/lists/*

# Assuming requirements.txt file contains, Flask gunicorn, with versions specified
COPY requirements.txt ./requirements.txt
RUN pip wheel --wheel-dir /wheels -r requirements.txt

# ---------------------------------------------------------------------------
# Stage 2: Production Runtime
# ---------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PORT=5000

WORKDIR /app

# Security: create a non-root user/group
RUN groupadd --system app && \
    useradd --system --gid app --create-home --home-dir /app app

# Install pre-built wheels from builder (no compilation tools needed in runtime)
COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir /wheels/* && \
    rm -rf /wheels

# Copy application source code
COPY app.py ./

# Ensure the non-root user owns the application directory
RUN chown -R app:app /app

# Switch to non-root user
USER app

# Expose the application port
EXPOSE 5000

# Health check - uses Python stdlib to avoid needing `curl` in the slim image
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=3)"

# Production startup - gunicorn with workers and access logging
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--threads", "4", "--access-logfile", "-", "--error-logfile", "-", "app:app"]
