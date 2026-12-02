# Postflight

Drop in a PX4 `.ulg` flight log, see what happened, and get automatic flags for problems, each one a click away from the moment it happened.

[![CI](https://github.com/adarshnandina/post-flight/actions/workflows/ci.yml/badge.svg)](https://github.com/adarshnandina/post-flight/actions/workflows/ci.yml)

![Postflight analysing a log](docs/screenshot.png)

*The pyulog `sample.ulg` bench-test log: four ERROR messages give a red check, and clicking one zooms every plot to ±10 s around it. Battery and GPS are shown as "not in this log" because that firmware didn't record them.*

## Features

- Upload one `.ulg` (up to 50 MB); nothing is stored, everything is processed in memory.
- Flight summary: vehicle, firmware, hardware, duration, UTC start (when GPS time is logged), warning/error counts.
- Four time-synced plots (attitude with targets, altitude, battery voltage/current, a warnings-and-errors strip) that zoom together, plus a GPS track on OpenStreetMap whose marker follows the cursor.
- Four rule-based health checks (below). Click any event or log message to zoom every plot to ±10 s around it.
- "Load sample flight" button analyses a small bundled PX4 SITL log, so visitors can try it without a file.
- A topic a plot or check needs is missing? It's shown as "not in this log", never a crash.

## Quick start

You need [uv](https://docs.astral.sh/uv/) and Node 20+. uv installs Python 3.11+ itself if needed.

```bash
# backend (http://localhost:8000)
cd backend
uv sync
uv run uvicorn postflight.main:app --reload

# frontend (http://localhost:5173), in a second terminal
cd frontend
npm ci
npm run dev
```

The frontend calls relative `/api/...` paths; in dev, Vite proxies them to `http://localhost:8000`. Set `VITE_API_URL` to point at a different backend (the backend only allows CORS from `http://localhost:5173`).

### Run with Docker

The `Dockerfile` builds the frontend and serves it from FastAPI, so one container is the whole app:

```bash
docker build -t postflight .
docker run --rm -p 8000:8000 postflight   # http://localhost:8000
```

The image sets `STATIC_DIR=/app/static`; without that variable the backend serves only `/api` (local dev, tests). For HTTPS on a VM, see [DEPLOY.md](DEPLOY.md).

### Sample logs

- **Bundled sample** (`backend/postflight/data/sample.ulg`, used by the "Load sample flight" button and `GET /api/sample`): the PX4 v1.13 SITL log from the [PX4/pyulog](https://github.com/PX4/pyulog) test folder. PX4 Flight Review logs are shared under CC-BY; credit goes to the PX4 project and pyulog authors.
- **Test fixtures** in `backend/tests/fixtures/` come from the `test/` folder of [PX4/pyulog](https://github.com/PX4/pyulog): an old-firmware bench log and a PX4 v1.13 SITL log.
- **Real flights:** download public logs from [PX4 Flight Review](https://review.px4.io) (the *Download* button on a log page) and keep them in `logs/`, which is git-ignored.

## How the checks work

Each check is a pure function in `backend/postflight/checks.py`; every threshold lives in `backend/postflight/thresholds.py` with a note on where it came from. They are **starting values to tune on real logs**.

| Check | Warns when | Fails when |
| --- | --- | --- |
| Battery sag | voltage ≥ 8 % below its trailing 5 s median, or per-cell voltage < 3.5 V (needs cell count) | per-cell voltage < 3.3 V |
| Vibration | accel vibration metric > 15 m/s² for ≥ 1 s | > 30 m/s² for ≥ 1 s |
| GPS quality | gap between samples > 1 s, fix type < 3, or < 6 satellites | gap > 5 s |
| Failsafes and log errors | any WARNING log message | any failsafe flag, or any ERROR-or-worse message |

For every check: only the armed part of the flight is evaluated when arming state is logged (otherwise the whole log, and the summary says so); events closer than 2 s merge into one; the status is the worst event found, `ok` if none, `unavailable` if the data is missing. See [NOTES.md](NOTES.md) for the assumptions behind each.

## Development

```bash
cd backend && uv run ruff check . && uv run pytest                           # lint + tests
cd frontend && npm run lint && npx tsc --noEmit && npm test && npm run build
```

CI runs exactly these on every push and pull request. Backend tests build synthetic inputs in code so each threshold is tested exactly; frontend tests cover the pure helpers and the API client (errors, sample loading).

```
backend/postflight/   main.py (routes, static serving)  parser.py  checks.py  thresholds.py  models.py  data/sample.ulg
backend/tests/        test_parser.py  test_checks.py  test_api.py  fixtures/
frontend/src/         App.tsx  api.ts  lib.ts  types.ts  components/
Dockerfile  .dockerignore  deploy/ (Caddyfile, update.sh)  DEPLOY.md
```

## More

- [DEPLOY.md](DEPLOY.md): Docker + Caddy deployment on an Azure Ubuntu VM (nginx alternative included)
- [ROADMAP.md](ROADMAP.md): what's next
- [CHANGELOG.md](CHANGELOG.md): what changed
- [NOTES.md](NOTES.md): topics found in real logs, assumptions, threshold sources
- [AI_REVIEW.md](AI_REVIEW.md): cases where AI-written code was wrong and how it was caught
