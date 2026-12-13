"""End-to-end API tests: upload a resume -> search -> ranked jobs with apply links."""
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from tests.conftest import FIXTURES  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:  # "with" runs the startup code (loads matcher)
        yield c


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_upload_then_search(client):
    with open(FIXTURES / "sample_resume.pdf", "rb") as f:
        r = client.post("/api/resume/upload", files={"file": ("cv.pdf", f, "application/pdf")})
    assert r.status_code == 200, r.text
    data = r.json()
    assert "Python" in data["profile"]["skills"]

    r = client.post("/api/jobs/search", json={"profile": data["profile"], "resume_text": data["resume_text"]})
    assert r.status_code == 200, r.text
    result = r.json()
    assert result["demo_mode"] is True
    assert result["total"] > 0
    scores = [j["match_score"] for j in result["jobs"]]
    assert scores == sorted(scores, reverse=True)
    first = result["jobs"][0]
    assert first["apply"]["url"].startswith("https://")
    assert "matched_skills" in first and "missing_skills" in first


def test_upload_rejects_wrong_type(client):
    r = client.post("/api/resume/upload", files={"file": ("cv.txt", b"hello", "text/plain")})
    assert r.status_code == 400
    assert "PDF or DOCX" in r.json()["detail"]


def test_rate_limit(client):
    app.state.limiter.max_calls = 2
    app.state.limiter._calls.clear()
    codes = [client.post("/api/jobs/search", json={"profile": {}}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    app.state.limiter.max_calls = 1000
