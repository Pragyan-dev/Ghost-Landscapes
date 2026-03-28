#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOST="${HOST:-127.0.0.1}"
PORT="${1:-8000}"

echo "Serving Ghost Landscapes demo from ${ROOT_DIR}/web"
echo "Open: http://${HOST}:${PORT}"

cd "${ROOT_DIR}/web"
exec python3 -m http.server "${PORT}" --bind "${HOST}"
