import io

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from postflight import __version__
from postflight.checks import run_checks
from postflight.models import AnalysisResult
from postflight.parser import InvalidLogError, build_series, parse_log

MAX_UPLOAD_BYTES = 200 * 1024 * 1024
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
            raise HTTPException(413, "File is larger than the 200 MB limit.")
    return _analyze_bytes(buf.getvalue(), file.filename or "upload.ulg")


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
