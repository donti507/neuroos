FROM node:20-slim AS frontend-builder
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app

RUN useradd --create-home --shell /bin/bash neuroos
COPY pyproject.toml requirements.lock.txt ./
COPY src ./src
COPY --from=frontend-builder /frontend/dist ./frontend/dist

RUN pip install --no-cache-dir -e .

RUN mkdir -p /data/cache /data/anatomy /app/data && chown -R neuroos:neuroos /app /data
USER neuroos

ENV PYTHONPATH=/app/src
ENV NEUROOS_CACHE_DIR=/data/cache
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import httpx; r=httpx.get('http://127.0.0.1:8000/api/v1/ready', timeout=3.0); assert r.status_code==200"

CMD ["uvicorn", "neuroos.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
