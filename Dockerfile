# Single image: builds the web app, then serves it and the API from one process.
#
# One origin, one container. Caddy on the host terminates TLS and reverse-proxies
# the whole domain here, so /, /insights and /api are same-origin by construction
# and no CORS configuration exists anywhere.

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
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TAXMORALE_MODEL_ROOT=/app/model \
    TAXMORALE_BUNDLE_VERSION=v1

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
    CMD python -c "import urllib.request,sys; \
sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).status==200 else 1)"

CMD ["uvicorn", "taxmorale_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
