FROM node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS web
WORKDIR /web
COPY apps/web/package*.json ./
RUN npm ci
COPY apps/web/index.html apps/web/tsconfig.json ./
COPY apps/web/public/drive.webmanifest public/
COPY apps/web/public/tierra-*.png public/
COPY apps/web/src/*.tsx apps/web/src/*.ts apps/web/src/*.css src/
RUN npm run build
FROM mcr.microsoft.com/playwright/python:v1.66.1-noble@sha256:1d5f6a9023d01cfbde83df74ac04bd7993bdde2ca3533ae78d1d06db8a2bc9f2 AS tests
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends g++ && rm -rf /var/lib/apt/lists/*
COPY tests/requirements.txt tests/
RUN pip install --no-cache-dir -r tests/requirements.txt
COPY tests tests
COPY apps/server apps/server
COPY robot robot
COPY docs/hardware docs/hardware
COPY protocol protocol
COPY --from=web /web/dist apps/web/dist
ENV REQUIRE_WEBKIT=1
CMD ["python","-m","pytest","-q","--tb=short"]

FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 AS server
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY apps/server/*.py apps/server/
COPY protocol/profiles.json protocol/
COPY --from=web /web/dist apps/web/dist
ARG VERSION=local
ENV TIERRA_VERSION=$VERSION PYTHONDONTWRITEBYTECODE=1
LABEL org.opencontainers.image.revision=$VERSION
CMD ["python","-m","uvicorn","apps.server.main:app","--host","0.0.0.0","--port","8000","--ws-max-size","32768"]
