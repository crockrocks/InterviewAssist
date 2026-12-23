# One container: the React build, served by the FastAPI app.
FROM node:22-alpine AS web
WORKDIR /web
COPY interview/package.json interview/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY interview/index.html interview/tsconfig.json interview/vite.config.ts interview/tailwind.config.js interview/postcss.config.js ./
COPY interview/public public
COPY interview/src src
ARG BASE_PATH=/
RUN BASE_PATH=$BASE_PATH npm run build

FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY interview/backend/requirements.txt .
RUN pip install -r requirements.txt
COPY interview/backend/ ./
COPY --from=web /web/dist /app/dist
ENV DIST_DIR=/app/dist DATA_DIR=/data FASTEMBED_CACHE_PATH=/data/fastembed MLFLOW_TRACKING_URI=sqlite:////data/mlflow.db GIT_PYTHON_REFRESH=quiet
RUN useradd -m app && mkdir -p /data && chown app /data
USER app
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
