from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from postflight import __version__
from postflight.main import app, mount_frontend
from postflight.models import AnalysisResult

client = TestClient(app)


def _post(name: str, content: bytes):
    return client.post("/api/analyze", files={"file": (name, content, "application/octet-stream")})


def test_health() -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "version": __version__}


def test_analyze_returns_valid_result(old_log_path: Path) -> None:
    r = _post("sample.ulg", old_log_path.read_bytes())
    assert r.status_code == 200
    result = AnalysisResult.model_validate(r.json())
    assert result.summary.filename == "sample.ulg"
    assert result.series.attitude.available
    assert [c.id for c in result.checks] == [
        "battery_sag", "vibration", "gps_quality", "failsafes_errors",
    ]
    by_id = {c.id: c for c in result.checks}
    assert by_id["battery_sag"].status == "unavailable"  # no battery topic in this log
    assert by_id["failsafes_errors"].status == "fail"  # 4 ERROR messages


def test_unavailable_series_keep_all_keys(old_log_path: Path) -> None:
    body = _post("sample.ulg", old_log_path.read_bytes()).json()
    assert body["series"]["battery"] == {
        "available": False, "t_s": [], "voltage_v": [], "current_a": [],
    }
    assert set(body["series"]) == {"attitude", "altitude", "battery", "gps"}


def test_analyze_sitl_log_is_valid_json_without_nan(sitl_log_path: Path) -> None:
    r = _post("sitl.ulg", sitl_log_path.read_bytes())
    assert r.status_code == 200
    assert "NaN" not in r.text
    assert r.json()["series"]["gps"]["available"] is True


def test_non_ulog_returns_400() -> None:
    r = _post("notes.txt", b"this is not a flight log")
    assert r.status_code == 400
    assert "ULog" in r.json()["detail"]


def test_empty_file_returns_400() -> None:
    assert _post("empty.ulg", b"").status_code == 400


def test_missing_file_field_returns_422() -> None:
    assert client.post("/api/analyze").status_code == 422


def test_oversize_upload_returns_413(monkeypatch) -> None:
    monkeypatch.setattr("postflight.main.MAX_UPLOAD_BYTES", 10)
    assert _post("big.ulg", b"x" * 100).status_code == 413


def test_truncated_and_corrupted_logs_never_crash(sitl_log_path: Path) -> None:
    raw = sitl_log_path.read_bytes()
    corrupted = bytearray(raw)
    for i in range(1000, len(corrupted), 997):
        corrupted[i] = (corrupted[i] + 1) % 256
    for data in (raw[:200], raw[: len(raw) // 3], raw[:-5], bytes(corrupted)):
        assert _post("broken.ulg", data).status_code in (200, 400)


def test_sample_matches_analyze_shape() -> None:
    r = client.get("/api/sample")
    assert r.status_code == 200
    result = AnalysisResult.model_validate(r.json())
    assert result.summary.filename == "sample.ulg"
    assert result.series.gps.available and result.series.battery.available
    assert len(result.checks) == 4


def test_frontend_mount_serves_files_and_spa_fallback(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<html>app</html>")
    (tmp_path / "app.js").write_text("console.log(1)")
    spa = FastAPI()

    @spa.get("/api/ping")
    def ping() -> dict[str, str]:
        return {"ok": "yes"}

    assert mount_frontend(spa, str(tmp_path))
    c = TestClient(spa)
    assert c.get("/api/ping").json() == {"ok": "yes"}  # not shadowed by the mount
    assert "app" in c.get("/").text
    assert c.get("/app.js").text == "console.log(1)"
    assert "app" in c.get("/some/client/route").text  # SPA fallback
    assert c.get("/api/nope").status_code == 404  # unknown API paths stay 404


def test_frontend_mount_skipped_when_missing(tmp_path: Path) -> None:
    assert not mount_frontend(FastAPI(), None)
    assert not mount_frontend(FastAPI(), str(tmp_path / "nope"))
