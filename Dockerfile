FROM node:22-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --include=dev --no-audit --no-fund
COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
COPY frontend/src/ ./src/
COPY frontend/public/page.svg ./public/page.svg
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 PORT=10000 MOCK_MODE=true LIVE_ADAPTION_MODE=false \
    LIVE_MAX_CALLS=60 LIVE_REQUESTS_PER_MINUTE=8
COPY backend/requirements.txt ./backend/requirements.txt
RUN python -m pip install --no-cache-dir -r backend/requirements.txt
COPY backend/app/ ./backend/app/
COPY serve.py ./
COPY --from=ui /ui/dist/ ./frontend/dist/
USER 10001:10001
RUN python -c "import serve; assert (serve.DIST / 'index.html').is_file()"
EXPOSE 10000
CMD ["python", "serve.py"]
