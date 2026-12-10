FROM python:3.11-slim AS backend-base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy \
    HF_HOME=/home/app/.cache/huggingface ANONYMIZED_TELEMETRY=False
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv==0.13.13
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY backend/ backend/
COPY utils/ utils/
COPY scripts/ scripts/
COPY training/ training/
COPY knowledge/ knowledge/
COPY LICENSE ./
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --create-home app \
    && mkdir -p artifacts/runtime artifacts/models train/images /home/app/.cache/huggingface \
    && chown -R app:app artifacts /home/app train \
    && chmod 700 artifacts/runtime
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health')"
CMD ["uvicorn", "backend.app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log", "--proxy-headers", "--forwarded-allow-ips", "*"]

# No ML dependencies, checkpoints or cloud credentials required for basic demo.
FROM backend-base AS backend-lite
USER app

# Preserve the full inference/vector deployment as the default backend target.
FROM backend-base AS backend
RUN uv sync --frozen --no-dev --extra inference --extra rag
USER app

FROM node:22.14.0-alpine AS frontend-builder
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM nginx:1.28.0-alpine AS frontend
COPY deployment/nginx.conf /etc/nginx/nginx.conf
COPY --from=frontend-builder /web/dist /usr/share/nginx/html
USER nginx
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD wget -q -O /dev/null http://127.0.0.1:8080/
CMD ["nginx", "-g", "daemon off;"]
