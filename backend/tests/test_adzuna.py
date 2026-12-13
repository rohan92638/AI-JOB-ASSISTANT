"""
Adzuna tests. All mocked: the free Adzuna plan has only 25 real calls, so tests never use the network.
"""
import logging
from unittest.mock import MagicMock

import requests

from app.config import Settings
from app.services import cache as cache_module
from app.services.cache import Cache
from app.services.job_fetcher import JobFetcher, normalize_adzuna

SECRET_ID = "adz-id-SECRET"
SECRET_KEY = "adz-key-SECRET"

ADZUNA_ITEM = {
    "id": "9", "title": "<strong>Python</strong> Developer", "company": {"display_name": "Infosys"},
    "location": {"display_name": "Bengaluru, Karnataka"}, "description": "Python and Django. 2-4 years experience.",
    "redirect_url": "https://www.adzuna.in/land/ad/9", "created": "2026-12-02T00:00:00Z",
    "salary_min": 800000, "salary_max": 1200000, "salary_is_predicted": "0",
}
JSEARCH_ITEM = {
    "job_id": "abc", "job_title": "Backend Engineer", "employer_name": "TCS",
    "job_apply_link": "https://www.linkedin.com/jobs/view/1", "job_publisher": "LinkedIn",
    "job_city": "Bengaluru", "job_country": "IN", "job_description": "Python",
}


def _fetcher(tmp_path, jsearch="", ttl_hours=6):
    s = Settings()
    s.JSEARCH_API_KEY = jsearch
    s.ADZUNA_APP_ID, s.ADZUNA_APP_KEY, s.ADZUNA_COUNTRY = SECRET_ID, SECRET_KEY, "in"
    s.GREENHOUSE_COMPANIES, s.LEVER_COMPANIES = [], []
    s.CACHE_DB_PATH = str(tmp_path / "c.sqlite3")
    return JobFetcher(s, Cache(s.CACHE_DB_PATH, ttl_hours))


def _fake_get(calls, adzuna_status=200, adzuna_results=None):
    """Fake requests.get: Adzuna answers with adzuna_status, JSearch with one job."""
    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append((url, dict(params or {})))
        resp = MagicMock()
        if "adzuna" in url and adzuna_status != 200:
            resp.status_code = adzuna_status
            # Like the real error, the message contains the full URL with both keys
            err = requests.HTTPError(f"{adzuna_status} Client Error for url: {url}?app_id={SECRET_ID}&app_key={SECRET_KEY}")
            err.response = resp
            resp.raise_for_status.side_effect = err
            return resp
        resp.raise_for_status.return_value = None
        if "adzuna" in url:
            resp.json.return_value = {"count": 1, "results": adzuna_results if adzuna_results is not None else [ADZUNA_ITEM]}
        else:
            resp.json.return_value = {"status": "OK", "data": {"jobs": [JSEARCH_ITEM]}}
        return resp
    return fake_get


# ---------- normalize_adzuna ----------

def test_normalize_adzuna_fields():
    job = normalize_adzuna(ADZUNA_ITEM, "in")
    assert job["title"] == "Python Developer"           # HTML stripped
    assert job["company"] == "Infosys"
    assert job["location"] == "Bengaluru, Karnataka"
    assert job["source"] == "Adzuna"
    assert job["apply"]["url"] == "https://www.adzuna.in/land/ad/9"
    assert job["posted_at"].startswith("2026-12-02")
    assert job["experience_months"] == 24
    assert (job["salary_min"], job["salary_max"], job["salary_currency"], job["salary_period"]) == (800000, 1200000, "INR", "YEAR")


def test_normalize_adzuna_hides_predicted_salary():
    job = normalize_adzuna({**ADZUNA_ITEM, "salary_is_predicted": "1"}, "in")
    assert job["salary_min"] is None and job["salary_max"] is None and job["salary_currency"] is None


def test_normalize_adzuna_salary_max_only_and_country_currency():
    item = {**ADZUNA_ITEM, "salary_min": None, "salary_max": 90000}
    assert normalize_adzuna(item, "in")["salary_currency"] == "INR"
    assert normalize_adzuna(item, "gb")["salary_currency"] == "GBP"


def test_normalize_adzuna_handles_missing_fields():
    job = normalize_adzuna({"title": "Data Analyst"}, "in")
    assert job["company"] == "Unknown company" and job["location"] == "Not specified"
    assert job["salary_min"] is None and job["posted_at"] is None


# ---------- fetch_adzuna ----------

def test_fetch_adzuna_request_params(tmp_path):
    f, calls = _fetcher(tmp_path), []
    f.session.get = _fake_get(calls)
    jobs = f.fetch_adzuna("Python Developer", "Bangalore")
    url, params = calls[0]
    assert url == "https://api.adzuna.com/v1/api/jobs/in/search/1"
    assert params["what"] == "Python Developer" and params["where"] == "Bangalore"
    assert params["results_per_page"] == 50 and params["max_days_old"] == 30
    assert len(jobs) == 1 and jobs[0]["salary_currency"] == "INR"


def test_fetch_adzuna_all_india_and_remote(tmp_path):
    f, calls = _fetcher(tmp_path), []
    f.session.get = _fake_get(calls)
    f.fetch_adzuna("Python Developer", "India")
    assert "where" not in calls[0][1]                   # whole country: no "where"
    f.fetch_adzuna("Python Developer", "", remote_only=True)
    assert calls[1][1]["what_or"] == "remote wfh"


def test_adzuna_results_are_cached(tmp_path):
    f, calls = _fetcher(tmp_path), []
    f.session.get = _fake_get(calls)
    f.fetch_adzuna("Python Developer", "Bangalore")
    f.fetch_adzuna("Python Developer", "Bangalore")
    assert len(calls) == 1                               # second search came from the cache


def test_adzuna_cache_key_has_no_secrets(tmp_path):
    f, calls = _fetcher(tmp_path), []
    f.session.get = _fake_get(calls)
    f.fetch_adzuna("Python Developer", "Bangalore")
    with f.cache._connect() as conn:
        keys = [row[0] for row in conn.execute("SELECT key FROM cache")]
    assert keys and not any(SECRET_ID in k or SECRET_KEY in k for k in keys)


def test_cache_lasts_6_hours(tmp_path, monkeypatch):
    c = Cache(str(tmp_path / "c.sqlite3"), 6)
    now = 1_000_000.0
    monkeypatch.setattr(cache_module.time, "time", lambda: now)
    c.set("k", [1])
    monkeypatch.setattr(cache_module.time, "time", lambda: now + 5.9 * 3600)
    assert c.get("k") == [1]                             # still cached after ~6 h
    monkeypatch.setattr(cache_module.time, "time", lambda: now + 6.1 * 3600)
    assert c.get("k") is None                            # expired after 6 h


def test_default_cache_ttl_is_6_hours(monkeypatch):
    monkeypatch.delenv("CACHE_TTL_HOURS", raising=False)
    from app import config
    assert config._int("CACHE_TTL_HOURS", 6) == 6


# ---------- errors: 429 limit reached etc. ----------

def test_adzuna_429_does_not_break_jsearch(tmp_path):
    f, calls = _fetcher(tmp_path, jsearch="k"), []
    f.session.get = _fake_get(calls, adzuna_status=429)
    r = f.search({"skills": [], "job_titles": ["Python Developer"], "location": "Bangalore"})
    assert r["sources"]["Adzuna"] == "error: HTTP 429 - API limit reached"
    assert r["sources"]["JSearch"].startswith("ok")
    assert [j["company"] for j in r["jobs"]] == ["TCS"]
    # Few results -> "all India" retry, but the failed Adzuna is NOT called again (saves calls)
    assert r["query"]["fallback_where"] == "India"
    assert sum(1 for url, _ in calls if "adzuna" in url) == 1


def test_adzuna_error_is_not_cached(tmp_path):
    f, calls = _fetcher(tmp_path), []
    f.session.get = _fake_get(calls, adzuna_status=429)
    for _ in range(2):
        try:
            f.fetch_adzuna("Python Developer", "Bangalore")
        except requests.HTTPError:
            pass
    assert len(calls) == 2                               # errors are retried next time, not cached


def test_adzuna_only_with_429_still_returns_a_response(tmp_path):
    f, calls = _fetcher(tmp_path), []                    # no JSearch key
    f.session.get = _fake_get(calls, adzuna_status=429)
    r = f.search({"skills": [], "job_titles": ["Python Developer"], "location": "Bangalore"})
    assert r["demo_mode"] is False and r["jobs"] == []
    assert "429" in r["sources"]["Adzuna"]


def test_adzuna_bad_key_hint(tmp_path):
    f, calls = _fetcher(tmp_path, jsearch="k"), []
    f.session.get = _fake_get(calls, adzuna_status=401)
    r = f.search({"skills": [], "job_titles": ["Python Developer"], "location": "India"})
    assert "check your API key" in r["sources"]["Adzuna"]


def test_errors_never_log_the_keys(tmp_path, caplog):
    f, calls = _fetcher(tmp_path, jsearch="k"), []
    f.session.get = _fake_get(calls, adzuna_status=401)
    with caplog.at_level(logging.DEBUG):
        r = f.search({"skills": [], "job_titles": ["Python Developer"], "location": "India"})
    everything = caplog.text + str(r)
    assert "Adzuna failed: HTTP 401" in caplog.text
    assert SECRET_ID not in everything and SECRET_KEY not in everything
