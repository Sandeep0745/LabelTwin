# Hosted demo image (scorecard phase 6, ADR-057): the API serves the built web app, so one container
# is the whole demo. Synthetic data only; AI is OFF unless you pass the GEMINI_* settings at run time.
# No .env, database, backups or demo passwords are copied in (see .dockerignore).
FROM node:22-slim AS web
WORKDIR /w
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
COPY apps/web ./
RUN npm run build

FROM python:3.12-slim
RUN pip install --no-cache-dir --default-timeout=120 --retries 6 uv
WORKDIR /app
COPY . .
RUN uv sync --frozen
COPY --from=web /w/dist /app/web-dist
ENV WEB_DIST_DIR=/app/web-dist \
    APP_ENV=demo \
    DEMO_DATA_ONLY=true \
    AI_REQUESTS_ENABLED=false \
    REGULATION_FETCH_ENABLED=false \
    DATABASE_URL=sqlite:////data/labeltwin.db \
    ARTIFACT_DIR=/data/artifacts
VOLUME /data
EXPOSE 8000
CMD ["sh", "deploy/start.sh"]
