#!/usr/bin/env bash
set -euo pipefail

IMAGE_NAME="pm-mvp"
CONTAINER_NAME="pm-mvp-app"
PORT="8000"
ENV_FILE=".env"

echo "Building Docker image: ${IMAGE_NAME}"
docker build -t "${IMAGE_NAME}" .

if docker ps -a --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}\$"; then
  echo "Removing existing container: ${CONTAINER_NAME}"
  docker rm -f "${CONTAINER_NAME}" >/dev/null
fi

echo "Starting container: ${CONTAINER_NAME}"
if [ -f "${ENV_FILE}" ]; then
  echo "Using environment file: ${ENV_FILE}"
  docker run -d --name "${CONTAINER_NAME}" --env-file "${ENV_FILE}" -p "${PORT}:8000" "${IMAGE_NAME}" >/dev/null
else
  echo "No .env file found at project root. OPENROUTER_API_KEY may be missing."
  docker run -d --name "${CONTAINER_NAME}" -p "${PORT}:8000" "${IMAGE_NAME}" >/dev/null
fi

echo "Server is up at http://localhost:${PORT}"
echo "Try:"
echo "  http://localhost:${PORT}/"
echo "  http://localhost:${PORT}/api/hello"
