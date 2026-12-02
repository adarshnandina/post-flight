# Changelog

## Unreleased

### Added
- `GET /api/sample` and a "Load sample flight" button, backed by a small PX4 SITL log bundled in the package (`backend/postflight/data/sample.ulg`, from the PX4/pyulog test folder).
- Single-container Docker image (multi-stage, non-root) in which FastAPI serves the built frontend, with an SPA fallback for non-`/api` paths. Enabled by the `STATIC_DIR` environment variable.
- `deploy/Caddyfile`, `deploy/update.sh` and `DEPLOY.md` for an Azure Ubuntu VM behind Caddy, with an nginx + certbot alternative.
- uv for backend dependency management, with a committed `uv.lock`; CI uses `uv sync --locked`.

### Changed
- Upload limit lowered from 200 MB to 50 MB for the public demo. The 413 message is plain-language, and the UI also explains a 413 from the reverse proxy.
- The frontend calls relative `/api/...` paths; the Vite dev server proxies `/api` to `http://localhost:8000`.
- Dev dependencies moved from an optional extra to a `dev` dependency group.

## 0.1.0

Initial version: ULog upload and analysis, four time-synced plots, GPS map, four health checks with click-to-jump, README, roadmap and notes.
