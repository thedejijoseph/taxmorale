# Single image: builds the web app, then serves it and the API from one process.
#
# One origin, one container. The container knows nothing about the domain or
# TLS — Traefik (managed by Dokploy) terminates TLS and routes the hostname to
# the port below. Because a single process serves /, /insights and /api, they
# are same-origin by construction and no CORS configuration exists anywhere.
#
# The listen port is configurable via PORT so the platform can assign it.

# ── stage 1: build the frontend ──────────────────────────────────────────────
FROM node:22-alpine AS web

WORKDIR /build
COPY apps/web/package.json apps/web/package-lock.json* ./
RUN npm ci --no-audit --no-fund || npm install --no-audit --no-fund
COPY apps/web/ ./
RUN npm run build

# ── stage 2: runtime ─────────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

# Match the interpreter the bundle was built and pickled with (see manifest.json).
# Both paths must be explicit: the package is pip-installed into site-packages,
# so paths resolved relative to its source location do not point into /app.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TAXMORALE_MODEL_ROOT=/app/model \
    TAXMORALE_BUNDLE_VERSION=v1 \
    TAXMORALE_WEB_DIST=/app/apps/web/dist \
    PORT=8000

WORKDIR /app

COPY apps/api/pyproject.toml apps/api/README.md ./apps/api/
COPY apps/api/taxmorale_api ./apps/api/taxmorale_api
RUN pip install --no-cache-dir ./apps/api

# The model bundle is the service's entire data dependency.
COPY model/ ./model/

COPY --from=web /build/dist ./apps/web/dist

# Run unprivileged: this process is internet-facing via the reverse proxy.
RUN useradd --create-home --uid 10001 taxmorale && chown -R taxmorale /app
USER taxmorale

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os,sys,urllib.request; \
sys.exit(0 if urllib.request.urlopen(f\"http://127.0.0.1:{os.environ.get('PORT','8000')}/api/health\", timeout=4).status==200 else 1)"

# Shell form so ${PORT} is expanded at run time; exec so uvicorn is PID 1 and
# receives the platform's stop signals directly.
CMD exec uvicorn taxmorale_api.main:app --host 0.0.0.0 --port "${PORT:-8000}"
