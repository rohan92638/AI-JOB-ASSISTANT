from unittest.mock import MagicMock

import requests

from app.config import Settings
from app.services.cache import Cache
from app.services.job_fetcher import (
    JobFetcher, build_queries, dedupe, normalize_adzuna, normalize_jsearch, normalize_title,
    required_experience_months,
)

JSEARCH_ITEM = {
    "job_id": "abc", "job_title": "Python Developer", "employer_name": "Infosys",
    "job_publisher": "LinkedIn", "job_apply_link": "https://www.linkedin.com/jobs/view/1",
    "job_apply_is_direct": False,
    "apply_options": [
        {"publisher": "LinkedIn", "apply_link": "https://www.linkedin.com/jobs/view/1", "is_direct": False},
        {"publisher": "Infosys Careers", "apply_link": "https://career.infosys.com/1", "is_direct": True},
    ],
    "job_description": "Python, Django. 3-5 years of experience.",
    "job_is_remote": False, "job_city": "Pune", "job_country": "IN",
    "job_posted_at_datetime_utc": "2026-12-01T10:00:00.000Z",
}
ADZUNA_ITEM = {
    "id": "9", "title": "<strong>Python</strong> Developer", "company": {"display_name": "Infosys"},
    "location": {"display_name": "Pune, Maharashtra"}, "description": "Python and Django role. Remote friendly.",
    "redirect_url": "https://www.adzuna.in/land/ad/9", "created": "2026-12-02T00:00:00Z", "salary_min": 600000,
}


def test_normalize_jsearch():
    job = normalize_jsearch(JSEARCH_ITEM)
    assert job["title"] == "Python Developer"
    assert job["location"] == "Pune, IN"
    assert job["apply"]["url"] == "https://career.infosys.com/1"
    assert job["experience_months"] == 36
    assert job["posted_at"].startswith("2026-12-01")


def test_normalize_adzuna_strips_html():
    job = normalize_adzuna(ADZUNA_ITEM)
    assert job["title"] == "Python Developer"
    assert job["is_remote"] is True
    assert job["apply"]["label"] == "Adzuna"


def test_dedupe_merges_links_and_keeps_company_site():
    a = normalize_adzuna(ADZUNA_ITEM)
    j = normalize_jsearch(JSEARCH_ITEM)
    merged = dedupe([a, j])
    assert len(merged) == 1
    m = merged[0]
    assert m["apply"]["is_company_site"]
    urls = [o["url"] for o in m["apply"]["other_links"]]
    assert "https://www.adzuna.in/land/ad/9" in urls


def test_required_experience():
    assert required_experience_months("Need 2-4 years exp") == 24
    assert required_experience_months("Minimum 3 years of relevant experience") == 36
    assert required_experience_months("Freshers can apply") == 0
    assert required_experience_months("Great team") is None


def test_build_queries():
    q = build_queries({"skills": ["Python", "Communication", "Docker"], "job_titles": ["Data Scientist"], "location": "Pune"})
    assert q == {"what": "Data Scientist", "where": "Pune", "skills_query": "Python Docker", "remote_only": False}
    q = build_queries({"skills": [], "job_titles": []}, remote_only=True)
    assert q["what"] == "Software Developer" and q["where"] == "" and q["remote_only"] is True
    q = build_queries({"skills": ["Python"]}, query="SCADA Engineer", location="Angul")
    assert q["what"] == "SCADA Engineer" and q["where"] == "Angul" and q["skills_query"] is None


def _settings(tmp_path, **kw):
    s = Settings()
    s.JSEARCH_API_KEY = kw.get("jsearch", "")
    s.ADZUNA_APP_ID = kw.get("adzuna", "")
    s.ADZUNA_APP_KEY = kw.get("adzuna", "")
    s.GREENHOUSE_COMPANIES = []
    s.LEVER_COMPANIES = []
    s.CACHE_DB_PATH = str(tmp_path / "c.sqlite3")
    return s


def test_demo_mode_returns_sample_jobs(tmp_path):
    s = _settings(tmp_path)
    f = JobFetcher(s, Cache(s.CACHE_DB_PATH, 1))
    r = f.search({"skills": ["Python"]})
    assert r["demo_mode"] is True
    assert len(r["jobs"]) >= 10


def test_one_failing_source_does_not_break_search(tmp_path):
    s = _settings(tmp_path, jsearch="k", adzuna="k")
    f = JobFetcher(s, Cache(s.CACHE_DB_PATH, 1))

    def fake_get(url, params=None, headers=None, timeout=None):
        resp = MagicMock()
        if "adzuna" in url:
            resp.status_code = 401
            err = requests.HTTPError("401")
            err.response = resp
            resp.raise_for_status.side_effect = err
        else:
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"data": [JSEARCH_ITEM]}
        return resp

    f.session.get = fake_get
    r = f.search({"skills": ["Python"], "job_titles": ["Python Developer"]})
    assert r["demo_mode"] is False
    assert "error: HTTP 401" in r["sources"]["Adzuna"]
    assert r["sources"]["JSearch"].startswith("ok")
    assert len(r["jobs"]) == 1  # both JSearch queries returned the same job -> deduped


def test_results_are_cached(tmp_path):
    s = _settings(tmp_path, jsearch="k")
    f = JobFetcher(s, Cache(s.CACHE_DB_PATH, 1))
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append(url)
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = {"data": [JSEARCH_ITEM]}
        return resp

    f.session.get = fake_get
    f.fetch_jsearch("Python Developer", "Pune")
    f.fetch_jsearch("Python Developer", "Pune")
    assert len(calls) == 1


def _jsearch_v2_fetcher(tmp_path, pages_by_cursor):
    """Fetcher whose fake JSearch v2 returns pages_by_cursor[cursor] (None = first page).
    A value of 'fail' makes that page return HTTP 500."""
    s = _settings(tmp_path, jsearch="k")
    f = JobFetcher(s, Cache(s.CACHE_DB_PATH, 1))
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append((url, dict(params)))
        page = pages_by_cursor[params.get("cursor")]
        resp = MagicMock()
        if page == "fail":
            resp.raise_for_status.side_effect = requests.HTTPError(response=MagicMock(status_code=500))
        else:
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"status": "OK", "data": page}
        return resp

    f.session.get = fake_get
    return f, calls


def test_jsearch_v2_endpoint_and_response_shape(tmp_path):
    # JSearch v2 lives at /search-v2 and nests the list: {"data": {"jobs": [...]}}
    f, calls = _jsearch_v2_fetcher(tmp_path, {None: {"cursor": "c2", "jobs": [JSEARCH_ITEM]}})
    jobs = f.fetch_jsearch("Python Developer", "Pune")
    url, params = calls[0]
    assert url.endswith("/search-v2")
    assert params["num_pages"] == "1"  # v2 returns nothing for num_pages > 1
    assert len(jobs) == 1 and jobs[0]["source"] == "JSearch"


def test_jsearch_v2_follows_cursor_for_more_pages(tmp_path):
    second = {**JSEARCH_ITEM, "job_id": "def", "job_title": "Backend Engineer"}
    f, calls = _jsearch_v2_fetcher(tmp_path, {
        None: {"cursor": "c2", "jobs": [JSEARCH_ITEM]},
        "c2": {"cursor": "c3", "jobs": [second]},
    })
    jobs = f.fetch_jsearch("Python Developer", "Pune", pages=2)
    assert [j["title"] for j in jobs] == ["Python Developer", "Backend Engineer"]
    assert len(calls) == 2 and calls[1][1]["cursor"] == "c2"


def test_jsearch_v2_stops_when_no_cursor(tmp_path):
    f, calls = _jsearch_v2_fetcher(tmp_path, {None: {"jobs": [JSEARCH_ITEM]}})
    assert len(f.fetch_jsearch("Python Developer", "Pune", pages=3)) == 1
    assert len(calls) == 1


def test_jsearch_v2_keeps_first_page_if_later_page_fails(tmp_path):
    f, _ = _jsearch_v2_fetcher(tmp_path, {None: {"cursor": "c2", "jobs": [JSEARCH_ITEM]}, "c2": "fail"})
    assert len(f.fetch_jsearch("Python Developer", "Pune", pages=2)) == 1


def test_jsearch_v2_remote_filter(tmp_path):
    f, calls = _jsearch_v2_fetcher(tmp_path, {None: {"jobs": []}})
    f.fetch_jsearch("Python Developer", "", remote_only=True)
    params = calls[0][1]
    assert params["work_from_home"] == "true" and "remote_jobs_only" not in params


def test_normalize_jsearch_v2_remote_and_currency():
    # v2 leaves job_is_remote False for remote jobs (location "Anywhere") and has no currency field
    item = {**JSEARCH_ITEM, "job_location": "Anywhere", "job_country": "IN",
            "job_min_salary": 800000, "job_max_salary": 1200000, "job_salary_period": "YEAR"}
    job = normalize_jsearch(item)
    assert job["is_remote"] is True
    assert job["salary_currency"] == "INR"
    assert normalize_jsearch(JSEARCH_ITEM)["salary_currency"] is None  # no salary -> no currency


def test_normalize_title_merges_variants():
    assert normalize_title("Sr. Python Dev (Remote) - Pune") == "senior python developer"
    assert normalize_title("Senior Python Developer") == "senior python developer"
    assert normalize_title("SDE II") == "software engineer"
    a = normalize_jsearch({**JSEARCH_ITEM, "job_id": "1", "job_title": "Sr. Python Developer"})
    b = normalize_jsearch({**JSEARCH_ITEM, "job_id": "2", "job_title": "Senior Python Developer (Hybrid)"})
    assert len(dedupe([a, b])) == 1


def _fake_session(calls, jobs_for):
    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append((url, dict(params or {})))
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = {"data": jobs_for(params or {})}
        return resp
    return fake_get


def test_remote_uses_jsearch_remote_filter(tmp_path):
    s = _settings(tmp_path, jsearch="k")
    f = JobFetcher(s, Cache(s.CACHE_DB_PATH, 1))
    calls = []
    f.session.get = _fake_session(calls, lambda p: [JSEARCH_ITEM] * 1)
    f.search({"skills": [], "job_titles": ["Python Developer"], "location": "Pune"}, remote_only=True)
    params = calls[0][1]
    assert params["work_from_home"] == "true"      # JSearch v2's remote filter
    assert params["query"] == "Python Developer"   # no "in remote" / no city
    assert params["num_pages"] == "1"              # v2: one page per call, more pages via cursor


def test_small_city_falls_back_to_all_india(tmp_path):
    s = _settings(tmp_path, jsearch="k")
    f = JobFetcher(s, Cache(s.CACHE_DB_PATH, 1))
    calls = []

    def jobs_for(params):
        if params["query"].endswith("in India"):
            return [{**JSEARCH_ITEM, "job_id": str(i), "job_title": f"Python Developer Team {i}"} for i in range(12)]
        return [JSEARCH_ITEM]  # only 1 job in the small city

    f.session.get = _fake_session(calls, jobs_for)
    r = f.search({"skills": [], "job_titles": ["Python Developer"], "location": "Angul"})
    assert r["query"]["fallback_where"] == "India"
    assert len(r["jobs"]) == 13
    assert any("all India" in k for k in r["sources"])


def test_no_fallback_when_enough_jobs(tmp_path):
    s = _settings(tmp_path, jsearch="k")
    f = JobFetcher(s, Cache(s.CACHE_DB_PATH, 1))
    calls = []
    many = [{**JSEARCH_ITEM, "job_id": str(i), "job_title": f"Python Developer Team {i}"} for i in range(12)]
    f.session.get = _fake_session(calls, lambda p: many)
    r = f.search({"skills": [], "job_titles": ["Python Developer"], "location": "Pune"})
    assert r["query"]["fallback_where"] is None
