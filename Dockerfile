# ---------- Stage 1: build the dashboard ----------
FROM node:20-slim AS dashboard
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --silent
COPY frontend/ ./
# Empty VITE_API_URL = same-origin API calls (single-port mode)
ENV VITE_API_URL=""
RUN npm run build

# ---------- Stage 2: backend + built dashboard ----------
FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY --from=dashboard /build/dist frontend/dist

WORKDIR /app/backend
# Data (database) and media folders live in volumes — see docker-compose.yml
RUN mkdir -p data /media/images /media/videos /media/posted /media/failed

EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
