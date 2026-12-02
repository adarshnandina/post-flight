import io
import os
from importlib import resources
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from postflight import __version__
from postflight.checks import run_checks
from postflight.models import AnalysisResult
from postflight.parser import InvalidLogError, build_series, parse_log

MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # public demo guard; Caddy enforces the same limit
CHUNK = 1024 * 1024

app = FastAPI(title="Postflight", version=__version__)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class HealthResponse(BaseModel):
    status: str
    version: str


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", version=__version__)


@app.post("/api/analyze", response_model=AnalysisResult)
async def analyze(file: UploadFile) -> AnalysisResult:
    """Parse one uploaded ULog in memory and return everything the UI needs."""
    buf = io.BytesIO()
    while chunk := await file.read(CHUNK):
        buf.write(chunk)
        if buf.tell() > MAX_UPLOAD_BYTES:
            raise HTTPException(
                413,
                f"This file is too large. The demo accepts logs up to "
                f"{MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
            )
    return _analyze_bytes(buf.getvalue(), file.filename or "upload.ulg")


@app.get("/api/sample", response_model=AnalysisResult)
def sample() -> AnalysisResult:
    """Analyse the small PX4 log bundled with the package."""
    data = resources.files("postflight").joinpath("data/sample.ulg").read_bytes()
    return _analyze_bytes(data, "sample.ulg")


def _analyze_bytes(data: bytes, filename: str) -> AnalysisResult:
    try:
        log = parse_log(data, filename)
    except InvalidLogError as exc:
        raise HTTPException(400, str(exc)) from exc
    return AnalysisResult(
        summary=log.summary,
        messages=log.messages,
        series=build_series(log),
        checks=run_checks(log),
    )


class SPAStaticFiles(StaticFiles):
    """StaticFiles that serves index.html for unknown non-API paths (client-side routing)."""

    async def get_response(self, path: str, scope):  # type: ignore[no-untyped-def]
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code == 404 and not path.startswith("api/"):
                return await super().get_response("index.html", scope)
            raise


def mount_frontend(application: FastAPI, directory: str | None) -> bool:
    """Mount the built frontend at "/" if `directory` exists. Call after all /api routes."""
    if not directory or not Path(directory).is_dir():
        return False
    application.mount("/", SPAStaticFiles(directory=directory, html=True), name="static")
    return True


mount_frontend(app, os.environ.get("STATIC_DIR"))
