# Stage 1: build the frontend
FROM node:20-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: backend + built frontend
FROM python:3.11-slim
WORKDIR /app
COPY backend/ /tmp/backend/
RUN pip install --no-cache-dir /tmp/backend && rm -rf /tmp/backend
COPY --from=frontend /build/dist /app/static
ENV STATIC_DIR=/app/static
RUN useradd --system --no-create-home postflight
USER postflight
EXPOSE 8000
CMD ["uvicorn", "postflight.main:app", "--host", "0.0.0.0", "--port", "8000"]
