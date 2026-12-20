FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY apps/web/package*.json ./
RUN npm ci
COPY apps/web/ .
RUN npm run build
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY apps/server apps/server
COPY protocol protocol
COPY --from=web /web/dist apps/web/dist
CMD ["python","-m","uvicorn","apps.server.main:app","--host","0.0.0.0","--port","8000","--ws-max-size","32768"]
