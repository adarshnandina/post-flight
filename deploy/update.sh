#!/usr/bin/env bash
# Run on the VM from the repo folder: ./deploy/update.sh
set -euo pipefail

git pull
docker build -t postflight .
docker rm -f postflight 2>/dev/null || true
docker run -d --name postflight --restart unless-stopped -p 127.0.0.1:8001:8000 postflight

# Wait up to ~30 s for the app to come up, then fail loudly.
for _ in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8001/api/health; then
    echo
    echo "Deployed OK."
    exit 0
  fi
  sleep 1
done
echo "ERROR: /api/health did not respond. Recent logs:" >&2
docker logs --tail 50 postflight >&2
exit 1
