# Postflight — Build Spec for Claude Code

Nov 26, 2026 · @Adarsh Kumar Reddy Nandina

## Purpose and context

Postflight is a small app for analysing PX4 drone flight logs (`.ulg`): load a log, see what happened in the flight, and get automatic flags for problems with a click-through to the moment they happened. It is a portfolio project for a working-student role building an internal flight-log analysis tool with AI coding agents, so **how it is built matters as much as what it does**: tests, CI, versioned releases and a reviewed codebase.

- **Users:** flight-test and drone engineers who want a quick health check after a flight.
- **Time budget:** two days. Day 1 ships v0.1.0 (load and plot), Day 2 ships v0.2.0 (health checks and polish).
- **Builder:** Claude Code implements from this spec; Adarsh reviews, tests and commits every change himself.

## Working rules for Claude Code

Claude Code writes the code; Adarsh owns every commit, branch, tag and push.

1. **Never run `git commit`, `git push`, `git tag` or create PRs.** Stop and summarise the change so Adarsh can review and commit it.
2. **Work one milestone step at a time** (see Milestones). After each step, stop, list the files changed and say how to run and test it.
3. **Write tests with every feature**, in the same step. A feature without a passing test is not done.
4. **Inspect the sample log before assuming topic or field names.** PX4 topic names and fields vary between firmware versions. Print the topics and fields actually present, then write the parser against those.
5. **Never crash on a missing topic.** If a topic a plot or check needs is absent, return it as unavailable and show that in the UI.
6. **Keep it simple.** No auth, no database, no Docker, no state management library. Prefer standard library and the listed dependencies.
7. **Record assumptions.** When something is ambiguous, pick the simplest option, note it in `NOTES.md`, and mention it in the step summary.
8. **Type everything.** Python type hints with Pydantic response models; TypeScript in strict mode.

## Scope

The two-day build covers loading, plotting and four health checks; everything else goes to the roadmap as open issues.

| In scope (v0.1.0 + v0.2.0) | Out of scope (ROADMAP.md) |
| --- | --- |
| Upload one `.ulg` file at a time | Comparing two flights side by side |
| Flight summary: vehicle, firmware, duration, log messages | CSV and HTML report export |
| Four time-synced plots + GPS map | ROS 2 bag export |
| Four rule-based health checks with click-to-jump | Attitude tracking error check |
| pytest + Vitest tests, GitHub Actions CI | Electron installers (.dmg / .exe) |
| README, CHANGELOG, ROADMAP, AI\_REVIEW | ArduPilot and MAVLink tlog formats |
| Stretch: Electron dev wrapper | Saving uploaded logs or user accounts |

## Tech stack and repo layout

A Python FastAPI backend parses logs and runs checks; a React + TypeScript frontend draws everything.

| Layer | Choice |
| --- | --- |
| Backend | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, `pyulog`, NumPy |
| Frontend | React 18 + TypeScript (strict), Vite, `react-plotly.js`, `react-leaflet` |
| Tests | pytest + FastAPI `TestClient` (backend); Vitest (frontend) |
| Lint | Ruff (backend); ESLint + `tsc --noEmit` (frontend) |
| CI | GitHub Actions |
| Stretch | Electron (dev wrapper only) |

```
postflight/
  backend/
    postflight/
      main.py          # FastAPI app and routes
      parser.py        # ULog -> summary, series, messages
      checks.py        # health checks
      thresholds.py    # all check thresholds in one place
      models.py        # Pydantic response models
    tests/
      fixtures/        # sample .ulg files
      test_parser.py
      test_checks.py
      test_api.py
    pyproject.toml
  frontend/
    src/
      App.tsx
      api.ts           # typed fetch wrapper
      types.ts         # mirrors backend models
      components/      # Upload, SummaryPanel, TimePlots, GpsMap, HealthPanel
    package.json
  .github/workflows/ci.yml
  README.md  CHANGELOG.md  ROADMAP.md  AI_REVIEW.md  NOTES.md
```

## Flight log data

Parse with `pyulog`, run checks on full-resolution data, and downsample only what is sent to the browser.

**Sample logs**

- **Test fixtures:** the sample `.ulg` files in the `test/` folder of the [PX4/pyulog repo](https://github.com/PX4/pyulog). Copy one or two small ones into `backend/tests/fixtures/`.
- **Real flights for demos:** Adarsh downloads 2–3 public logs from PX4 Flight Review by hand (ideally one clean flight and one with warnings). Keep them in `logs/`, which is git-ignored.

**Topics to use** (expected names; verify against the sample logs first, per working rule 4)

| Need | Expected topic | Expected fields |
| --- | --- | --- |
| Attitude, actual | `vehicle_attitude` | `q[0..3]` quaternion |
| Attitude, target | `vehicle_attitude_setpoint` | `q_d[0..3]` |
| Altitude | `vehicle_local_position` (fallback `vehicle_global_position`) | `z` (NED, negate for up) / `alt` |
| Battery | `battery_status` | `voltage_v`, `current_a`, `remaining` |
| GPS | `vehicle_gps_position` or `sensor_gps` | `lat`, `lon`, `fix_type`, `satellites_used` |
| Vehicle state | `vehicle_status` | `arming_state`, `nav_state`, failsafe flag |
| Vibration | `vehicle_imu_status` (fallback `sensor_combined`) | vibration metric / accelerometer |
| Log messages | pyulog `logged_messages` | level, timestamp, text |

**Rules**

- Convert timestamps from microseconds to **seconds since log start**, everywhere.
- Convert quaternions to roll, pitch, yaw in **degrees**.
- GPS `lat`/`lon` may be stored as degrees or as integers ×1e7 depending on firmware; detect and normalise to degrees.
- When a topic has several instances (`multi_id`), use instance 0 and note the choice.
- Downsample each plotted series to at most **2,000 points** with min/max bucketing, so spikes stay visible.
- Reject files that are not valid ULog with a clear 400 error; cap uploads at **50 MB** (public demo; originally 200 MB).

## Backend API

Two endpoints: one health check and one that turns an uploaded log into everything the UI needs.

| Method | Path | Does |
| --- | --- | --- |
| GET | `/api/health` | Returns `{"status": "ok", "version": "0.x.y"}` |
| POST | `/api/analyze` | Multipart upload of one `.ulg`; returns `AnalysisResult` |

`AnalysisResult` (Pydantic, mirrored in `frontend/src/types.ts`):

```
AnalysisResult
  summary:
    filename, vehicle_name, firmware_version, hardware,
    start_time_utc | null, duration_s, topic_count
  messages: [ { t_s, level, text } ]          # autopilot log messages
  series: {                                   # keyed by plot group
    attitude: { available, t_s[], roll[], pitch[], yaw[],
                roll_sp[], pitch_sp[], yaw_sp[] }
    altitude: { available, t_s[], alt_m[] }
    battery:  { available, t_s[], voltage_v[], current_a[] }
    gps:      { available, t_s[], lat[], lon[] }
  }
  checks: [ HealthCheck ]                     # empty list in v0.1.0

HealthCheck
  id, name, status: "ok" | "warn" | "fail" | "unavailable",
  summary: str,
  events: [ { t_start_s, t_end_s, message } ]
```

- An unavailable series has `available: false` and empty arrays, never a missing key.
- Enable CORS for the Vite dev server (`http://localhost:5173`) only.
- Processing is in memory; nothing is saved to disk after the request.

## Frontend

One page: upload on top, then summary and health flags, then plots and map, all sharing one time cursor.

**Layout, top to bottom**

1. **Upload:** drag-and-drop zone plus a file picker; shows progress and any API error in plain words.
2. **Summary panel:** vehicle, firmware, hardware, duration, start time, and a count of warnings/errors from the log messages.
3. **Health panel (v0.2.0):** one row per check with a status badge (ok / warn / fail / unavailable) and its summary. Each event is a clickable timestamp.
4. **Time plots:** four stacked Plotly charts sharing one x-axis in seconds: attitude (actual solid, target dashed, roll/pitch/yaw), altitude, battery voltage and current (two y-axes), and a log-message strip marking each warning/error.
5. **GPS map:** Leaflet track on OpenStreetMap tiles with start and end markers and a marker for the current cursor time.
6. **Log messages table:** time, level, text; filterable by level.

**Interactions**

- Zooming or panning one plot zooms all of them (shared x-range state in `App.tsx`).
- Clicking a health event or a log message zooms the plots to ±10 s around it and moves the map marker.
- Hovering a plot moves the map marker to that time.
- An unavailable series shows a short "not in this log" note instead of an empty chart.

Keep styling plain and readable: system font, one accent colour, status colours only for badges.

## Health checks (v0.2.0)

Four rule-based checks, each a pure function `(parsed_log) -> HealthCheck`, with every threshold in `thresholds.py`.

| Check | Data | Warn when | Fail when |
| --- | --- | --- | --- |
| Battery sag | `battery_status` | Voltage drops ≥ 8% below its rolling 5 s median; or per-cell voltage < 3.5 V (only if cell count is logged) | Per-cell voltage < 3.3 V |
| Vibration | `vehicle_imu_status` (fallback: rolling std of accel magnitude from `sensor_combined`) | Above warn threshold for ≥ 1 s | Above fail threshold for ≥ 1 s |
| GPS quality | GPS topic | Gap between samples > 1 s, fix type < 3, or < 6 satellites | Gap > 5 s |
| Failsafes and log errors | `vehicle_status`, log messages | Any WARNING-level log message | Any failsafe flag set, or any ERROR-level (or worse) message |

**Rules for every check**

- Evaluate only while armed when arming state is logged; otherwise use the whole log and say so in `summary`.
- Merge events closer than 2 s into one event with a start and end time.
- Status = worst event found; `ok` with no events; `unavailable` when the needed topic is missing.
- `summary` is one plain sentence, e.g. "Voltage sagged 3 times; lowest 3.41 V/cell at 212 s."
- Thresholds are **starting values** to tune on real logs, each with a comment saying where it came from.

**Open question:** the vibration thresholds depend on which metric the logs contain. Adarsh sets them from the PX4 vibration-analysis docs after rule 4 shows which fields exist.

## Testing and CI

Every push and PR runs lint, type checks, tests and the frontend build; a red CI blocks the release tag.

**Backend tests (pytest)**

- `test_parser.py`: the fixture log parses; summary fields are filled; timestamps start near 0 and increase; series lengths match; downsampled series are ≤ 2,000 points; a missing topic gives `available: false`.
- `test_checks.py`: for each check, one synthetic "clean" input returning `ok` and one synthetic "bad" input returning `warn` or `fail` with the right event times. Build these inputs in code (small NumPy arrays), not from real logs, so each threshold is tested exactly. Also one test for event merging and one for `unavailable`.
- `test_api.py`: `/api/health` returns ok; `/api/analyze` with the fixture returns a valid `AnalysisResult`; a non-ULog file returns 400.

**Frontend tests (Vitest)**

- Pure helpers: time formatting, the ±10 s zoom calculation, status-to-colour mapping.
- `api.ts` handles a 400 error and shows its message.

**`.github/workflows/ci.yml`**

- Triggers: push and pull\_request.
- Job `backend`: Python 3.11, install, `ruff check`, `pytest`.
- Job `frontend`: Node 20, `npm ci`, `npm run lint`, `tsc --noEmit`, `npm test`, `npm run build`.
- Add a CI status badge to the README.

## Milestones

Claude Code stops after each numbered step; Adarsh reviews, runs the tests, and commits on a feature branch before the next step.

**Day 1 — v0.1.0: load and plot** (branch `feat/v0.1-load-and-plot`)

1. Scaffold backend and frontend, `/api/health`, CI workflow, empty docs files. *Done when:* CI is green on a first push.
2. Inspect the fixture log, then write `parser.py` with summary, messages and series. *Done when:* `test_parser.py` passes and `NOTES.md` lists the topics found.
3. `/api/analyze` with Pydantic models. *Done when:* `test_api.py` passes.
4. Frontend upload, summary panel, messages table. *Done when:* uploading the fixture shows its summary.
5. Time plots with shared zoom, and the GPS map. *Done when:* a real Flight Review log plots correctly and zoom is synced.

- [ ] Adarsh: merge to `main`, update CHANGELOG, tag **v0.1.0**, create a GitHub release.

**Day 2 — v0.2.0: health checks and polish** (branch `feat/v0.2-health-checks`)

6. `thresholds.py` and the four checks in `checks.py`. *Done when:* `test_checks.py` passes.
7. Health panel and click-to-jump from events and log messages. *Done when:* clicking an event zooms all plots and moves the map marker.
8. Run against 2–3 real logs; fix what breaks; tune thresholds. *Done when:* no crashes, and flags match what the plots show.
9. README with screenshot or GIF, ROADMAP issues, AI\_REVIEW template.

- [ ] Adarsh: one person tries it and gives feedback; fix one thing and link the issue.
- [ ] Adarsh: fill in AI\_REVIEW.md with 2–3 real cases.
- [ ] Adarsh: merge, update CHANGELOG, tag **v0.2.0**, create a GitHub release.

## Project docs

The docs are what a reviewer reads first, so each one has a specific job.

| File | Contents | Written by |
| --- | --- | --- |
| `README.md` | One-line pitch, screenshot or GIF, CI badge, features, quick start (backend + frontend commands), where to get sample logs, how checks work, link to ROADMAP | Claude Code drafts, Adarsh edits |
| `CHANGELOG.md` | Keep-a-Changelog format; one section per tag (Added / Fixed / Changed) | Adarsh |
| `ROADMAP.md` | Now / Next / Later, each item linking a GitHub issue with a priority label | Claude Code drafts, Adarsh prioritises |
| `AI_REVIEW.md` | Real cases where AI-written code was wrong and how it was caught | Adarsh only |
| `NOTES.md` | Topics found in logs, assumptions, threshold sources | Claude Code |

**ROADMAP backlog to open as issues** (in this order)

1. Compare two flights side by side (overlay plots, diff of check results)
2. Attitude tracking error check (target vs actual, per axis)
3. CSV and HTML report export
4. Electron installers for macOS and Windows
5. ROS 2 bag export via pyulog's `ulog2ros2bag`
6. ArduPilot DataFlash log support

**AI\_REVIEW.md template** (Claude Code creates the empty template; Adarsh fills it)

```markdown
## Case N: <short title>
- What the AI wrote:
- What was wrong:
- How I caught it: (test failed / plot looked wrong / code review)
- Fix:
- What I changed in my prompt or spec afterwards:
```

## Stretch: Electron wrapper

Only start this once v0.2.0 is tagged; if time runs out, it stays as roadmap item 4.

- Add `desktop/` with a minimal Electron main process that starts the backend with Uvicorn as a child process, waits for `/api/health`, then opens a window on the built frontend.
- Stop the backend when the window closes.
- `npm run desktop` runs it in development. No installers, no code signing, no bundled Python.
- *Done when:* `npm run desktop` opens the app, a log can be analysed, and closing the window leaves no Python process running.
- Tag as **v0.3.0-alpha** and note in the README that it needs a local Python environment.
