FROM node:24-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2 \
    PITQUANT_FRONTEND_DIST=/app/frontend/dist MPLCONFIGDIR=/tmp/matplotlib \
    XDG_CACHE_HOME=/tmp/cache
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install '.[equity-baseline,postgres]' 'uvicorn>=0.29' reportlab httpx
COPY scripts ./scripts
COPY migrations ./migrations
COPY alembic.ini ./
COPY --from=frontend /build/dist ./frontend/dist
RUN useradd --uid 1000 --create-home pit && chown -R pit:pit /app
USER pit
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5)"
CMD ["python", "-m", "uvicorn", "pitquant.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
