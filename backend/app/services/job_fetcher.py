"""
Step 3: fetch real job openings from job-data APIs and convert them to ONE format.

Sources (all legal, no scraping):
  - JSearch  (Google for Jobs: LinkedIn, Indeed, Glassdoor, Naukri*, company sites)
  - Adzuna   (India job ads)
  - Greenhouse / Lever public company career boards (optional, per company)
If no source is configured, sample jobs are returned (demo mode).

Every job looks like this after normalising:
{
  "id", "title", "company", "location", "is_remote", "description",
  "posted_at" (ISO date or None), "salary_min", "salary_max", "salary_currency",
  "employment_type", "experience_months" (or None), "source",
  "apply": {"url", "label", "is_company_site", "other_links": [...]}
}
"""
import hashlib
import html
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

from app.config import DATA_DIR, Settings
from app.services.apply_links import choose_apply_link
from app.services.cache import Cache

log = logging.getLogger(__name__)


# ---------- helpers ----------

def strip_html(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


_EXP_RANGE = re.compile(r"(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)", re.IGNORECASE)
_EXP_MIN = re.compile(r"(?:minimum|min\.?|at least|atleast)?\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)(?:\s+of)?\s+(?:\w+\s+){0,3}experience", re.IGNORECASE)


def required_experience_months(text: str) -> int | None:
    """Guess required experience from a job description ("3-5 years" -> 36 months)."""
    if not text:
        return None
    m = _EXP_RANGE.search(text)
    if m and int(m.group(1)) <= 30:
        return int(m.group(1)) * 12
    m = _EXP_MIN.search(text)
    if m and int(m.group(1)) <= 30:
        return int(m.group(1)) * 12
    if re.search(r"\b(fresher|freshers|entry[- ]level|0 years)\b", text, re.IGNORECASE):
        return 0
    return None


def _iso(value) -> str | None:
    """Convert API dates (ISO text or unix ms/seconds) to an ISO string."""
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)):
            seconds = value / 1000 if value > 10**11 else value
            return datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat()
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).isoformat()
    except (ValueError, OSError, OverflowError):
        return None


def _num(value):
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _is_remote_text(*parts) -> bool:
    return any(re.search(r"\b(remote|work from home|wfh)\b", p or "", re.IGNORECASE) for p in parts)


# JSearch v2 often leaves out the salary currency, so guess it from the job's country
_COUNTRY_CURRENCY = {"IN": "INR", "US": "USD", "GB": "GBP", "CA": "CAD", "AU": "AUD", "SG": "SGD", "AE": "AED"}


def _job_id(source: str, raw_id, title: str, company: str) -> str:
    base = f"{source}:{raw_id or ''}:{title}:{company}"
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:16]


# ---------- normalisers (one per source) ----------

def normalize_jsearch(item: dict) -> dict:
    title = (item.get("job_title") or "").strip()
    company = (item.get("employer_name") or "Unknown company").strip()
    city, state, country = item.get("job_city"), item.get("job_state"), item.get("job_country")
    location = item.get("job_location") or ", ".join(p for p in (city, state, country) if p)
    description = (item.get("job_description") or "").strip()

    options = [
        {"publisher": o.get("publisher"), "url": o.get("apply_link"), "is_direct": o.get("is_direct")}
        for o in (item.get("apply_options") or [])
    ]
    # The main link is direct too when JSearch says so
    if item.get("job_apply_is_direct") and item.get("job_apply_link"):
        options.insert(0, {"publisher": f"{company} Careers", "url": item["job_apply_link"], "is_direct": True})

    exp = (item.get("job_required_experience") or {}).get("required_experience_in_months")
    currency = item.get("job_salary_currency") or _COUNTRY_CURRENCY.get((country or "").upper())
    # v2 never sets job_is_remote; remote searches come back with location "Anywhere" instead
    remote = bool(item.get("job_is_remote")) or (location or "").strip().lower() in ("anywhere", "remote")
    return {
        "id": _job_id("jsearch", item.get("job_id"), title, company),
        "title": title,
        "company": company,
        "company_logo": item.get("employer_logo"),
        "location": location or ("Remote" if item.get("job_is_remote") else "Not specified"),
        "is_remote": remote or _is_remote_text(title, location),
        "description": description,
        "posted_at": _iso(item.get("job_posted_at_datetime_utc") or item.get("job_posted_at_timestamp")),
        "salary_min": _num(item.get("job_min_salary")),
        "salary_max": _num(item.get("job_max_salary")),
        "salary_currency": currency if item.get("job_min_salary") or item.get("job_max_salary") else None,
        "salary_period": item.get("job_salary_period"),
        "employment_type": item.get("job_employment_type"),
        "experience_months": int(exp) if isinstance(exp, (int, float)) else required_experience_months(description),
        "source": "JSearch",
        "apply": choose_apply_link(options, item.get("job_apply_link"), item.get("job_publisher")),
    }


def normalize_adzuna(item: dict, country: str = "in") -> dict:
    title = strip_html(item.get("title") or "")
    company = ((item.get("company") or {}).get("display_name") or "Unknown company").strip()
    location = (item.get("location") or {}).get("display_name") or "Not specified"
    description = strip_html(item.get("description") or "")
    # Adzuna guesses a salary for many ads (salary_is_predicted = "1"). Only show real ones.
    predicted = str(item.get("salary_is_predicted") or "0") == "1"
    sal_min = None if predicted else _num(item.get("salary_min"))
    sal_max = None if predicted else _num(item.get("salary_max"))
    has_salary = sal_min is not None or sal_max is not None
    return {
        "id": _job_id("adzuna", item.get("id"), title, company),
        "title": title,
        "company": company,
        "company_logo": None,
        "location": location,
        "is_remote": _is_remote_text(title, location, description[:300]),
        "description": description,
        "posted_at": _iso(item.get("created")),
        "salary_min": sal_min,
        "salary_max": sal_max,
        # Adzuna salaries are yearly, in the currency of the country searched
        "salary_currency": _COUNTRY_CURRENCY.get(country.upper()) if has_salary else None,
        "salary_period": "YEAR" if has_salary else None,
        "employment_type": (item.get("contract_time") or item.get("contract_type") or "").upper() or None,
        "experience_months": required_experience_months(description),
        "source": "Adzuna",
        "apply": choose_apply_link([], item.get("redirect_url"), "Adzuna"),
    }


def normalize_greenhouse(item: dict, company: str) -> dict:
    title = (item.get("title") or "").strip()
    location = (item.get("location") or {}).get("name") or "Not specified"
    description = strip_html(item.get("content") or "")
    url = item.get("absolute_url")
    return {
        "id": _job_id("greenhouse", item.get("id"), title, company),
        "title": title,
        "company": company,
        "company_logo": None,
        "location": location,
        "is_remote": _is_remote_text(title, location),
        "description": description,
        "posted_at": _iso(item.get("updated_at") or item.get("first_published")),
        "salary_min": None, "salary_max": None, "salary_currency": None, "salary_period": None,
        "employment_type": None,
        "experience_months": required_experience_months(description),
        "source": "Greenhouse",
        "apply": choose_apply_link([{"publisher": f"{company} Careers", "url": url, "is_direct": True}], None, None),
    }


def normalize_lever(item: dict, company: str) -> dict:
    title = (item.get("text") or "").strip()
    cats = item.get("categories") or {}
    location = cats.get("location") or "Not specified"
    description = (item.get("descriptionPlain") or strip_html(item.get("description") or "")).strip()
    for block in item.get("lists") or []:
        description += "\n" + strip_html(block.get("text", "")) + "\n" + strip_html(block.get("content", ""))
    url = item.get("hostedUrl") or item.get("applyUrl")
    return {
        "id": _job_id("lever", item.get("id"), title, company),
        "title": title,
        "company": company,
        "company_logo": None,
        "location": location,
        "is_remote": (item.get("workplaceType") == "remote") or _is_remote_text(title, location),
        "description": description.strip(),
        "posted_at": _iso(item.get("createdAt")),
        "salary_min": None, "salary_max": None, "salary_currency": None, "salary_period": None,
        "employment_type": (cats.get("commitment") or "").upper() or None,
        "experience_months": required_experience_months(description),
        "source": "Lever",
        "apply": choose_apply_link([{"publisher": f"{company} Careers", "url": url, "is_direct": True}], None, None),
    }


# ---------- de-duplication ----------

_TITLE_WORDS = [
    (r"\bsr\b\.?", "senior"), (r"\bjr\b\.?", "junior"), (r"\bengg\b\.?", "engineer"),
    (r"\bdev\b", "developer"), (r"\bmgr\b", "manager"), (r"\bexec\b", "executive"),
    (r"\bassoc\b\.?", "associate"), (r"\bsoftware development engineer\b", "software engineer"),
    (r"\bsde\b", "software engineer"),
]


def normalize_title(title: str) -> str:
    """'Sr. Python Dev (Remote) - Pune' -> 'senior python developer'"""
    t = (title or "").lower()
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", t)              # drop (Remote), [Urgent]
    t = re.split(r"\s[-–|]\s", t)[0]                           # drop " - Pune", " | Hybrid"
    for pattern, repl in _TITLE_WORDS:
        t = re.sub(pattern, repl, t)
    t = re.sub(r"\b(remote|hybrid|onsite|on-site|wfh|work from home|urgent|hiring|immediate joiner)\b", " ", t)
    t = re.sub(r"\b(i{1,3}|iv|l[1-5])\b", " ", t)              # level suffixes: II, III, L2
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _dedupe_key(job: dict) -> str:
    def norm(s: str) -> str:
        return re.sub(r"[^a-z0-9]", "", (s or "").lower())
    company = re.sub(r"\b(pvt|private|ltd|limited|inc|llp|technologies|technology|solutions|india)\b", "", (job["company"] or "").lower())
    city = (job["location"] or "").split(",")[0]
    return f"{norm(normalize_title(job['title']))}|{norm(company)}|{norm(city)}"


def dedupe(jobs: list[dict]) -> list[dict]:
    """Keep one copy of each job. Merge the extra apply links into the kept one."""
    kept: dict[str, dict] = {}
    for job in jobs:
        key = _dedupe_key(job)
        if key not in kept:
            kept[key] = job
            continue
        main = kept[key]
        # Prefer the copy that has a company career link
        if job["apply"]["is_company_site"] and not main["apply"]["is_company_site"]:
            job, main = main, job
            kept[key] = main
        known = {main["apply"]["url"]} | {o["url"] for o in main["apply"]["other_links"]}
        extra = [{"publisher": job["apply"]["label"] or job["source"], "url": job["apply"]["url"]}] + job["apply"]["other_links"]
        for link in extra:
            if link["url"] and link["url"] not in known:
                main["apply"]["other_links"].append(link)
                known.add(link["url"])
        main["apply"]["other_links"] = main["apply"]["other_links"][:6]
        if len(job.get("description", "")) > len(main.get("description", "")):
            main["description"] = job["description"]
    return list(kept.values())


# ---------- search queries ----------

def build_queries(profile: dict, query: str | None = None, location: str | None = None,
                  remote_only: bool = False) -> dict:
    """Make search text from the profile, e.g. {'what': 'Python Developer', 'where': 'Bangalore', ...}."""
    skills = profile.get("skills") or []
    titles = profile.get("job_titles") or []
    if query and query.strip():
        what = query.strip()
    elif titles:
        what = titles[0]  # latest job title (see skill_extractor.extract_job_titles)
    elif skills:
        what = f"{skills[0]} Developer"
    else:
        what = "Software Developer"
    where = "" if remote_only else (location or profile.get("location") or "").strip()
    # Second query uses top skills, to find jobs whose title we didn't guess
    soft = {"Communication", "Leadership", "Problem Solving", "Agile", "Excel", "Git"}
    tech = [s for s in skills if s not in soft][:3]
    skills_query = " ".join(tech) if tech and not query else None
    return {"what": what, "where": where, "skills_query": skills_query, "remote_only": bool(remote_only)}


# ---------- the fetcher ----------

class JobFetcher:
    def __init__(self, settings: Settings, cache: Cache):
        self.s = settings
        self.cache = cache
        self.session = requests.Session()

    def _get_json(self, url: str, params: dict | None = None, headers: dict | None = None):
        resp = self.session.get(url, params=params, headers=headers, timeout=self.s.REQUEST_TIMEOUT_SECONDS)
        resp.raise_for_status()
        return resp.json()

    def _cached(self, key: str, fetch):
        hit = self.cache.get(key)
        if hit is not None:
            return hit
        value = fetch()
        self.cache.set(key, value)
        return value

    # --- individual sources (return raw lists so they can be cached) ---

    def fetch_jsearch(self, what: str, where: str, remote_only: bool = False, pages: int = 1) -> list[dict]:
        """
        JSearch v2 (GET /search-v2; the old /search now returns 404).
        Response: {"data": {"jobs": [...10 jobs...], "cursor": "..."}}.
        v2 returns NO jobs when num_pages > 1, so we always ask for one page and
        follow the cursor to get the next page (each page = one API call).
        """
        text = f"{what} in {where}" if where else what
        params = {"query": text, "num_pages": "1", "country": self.s.JSEARCH_COUNTRY, "date_posted": "month"}
        if remote_only:
            params["work_from_home"] = "true"  # v2's remote filter (v1's remote_jobs_only is ignored)
        headers = {"X-RapidAPI-Key": self.s.JSEARCH_API_KEY, "X-RapidAPI-Host": self.s.JSEARCH_HOST}
        url = f"https://{self.s.JSEARCH_HOST}/search-v2"

        def fetch_pages() -> list[dict]:
            items, cursor = [], None
            for page in range(max(1, pages)):
                page_params = {**params, "cursor": cursor} if cursor else params
                try:
                    data = self._get_json(url, page_params, headers)
                except requests.RequestException:
                    if page == 0:
                        raise          # first page failed: let the caller report the error
                    break              # a later page failed: keep the jobs we already have
                body = data.get("data") or {}
                if isinstance(body, list):  # old v1 shape: {"data": [...]}
                    return items + body
                items += body.get("jobs") or []
                cursor = body.get("cursor")
                if not cursor:
                    break
            return items

        key = f"jsearch-v2:{pages}:" + json.dumps(params, sort_keys=True)
        return [normalize_jsearch(i) for i in self._cached(key, fetch_pages)]

    def fetch_adzuna(self, what: str, where: str, remote_only: bool = False) -> list[dict]:
        params = {
            "app_id": self.s.ADZUNA_APP_ID, "app_key": self.s.ADZUNA_APP_KEY,
            "results_per_page": 50, "what": what, "content-type": "application/json",
            "max_days_old": 30,  # same "last month" window as JSearch
        }
        if remote_only:
            params["what_or"] = "remote wfh"  # Adzuna has no remote filter; ask for the words
        elif where and where.lower() != "india":
            params["where"] = where
        url = f"https://api.adzuna.com/v1/api/jobs/{self.s.ADZUNA_COUNTRY}/search/1"
        key = "adzuna:" + json.dumps({k: v for k, v in params.items() if k not in ("app_id", "app_key")}, sort_keys=True)
        data = self._cached(key, lambda: self._get_json(url, params))
        return [normalize_adzuna(i, self.s.ADZUNA_COUNTRY) for i in (data.get("results") or [])]

    def fetch_boards(self, keywords: list[str]) -> list[dict]:
        jobs = []
        for company in self.s.GREENHOUSE_COMPANIES:
            url = f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs"
            data = self._cached(f"gh:{company}", lambda: self._get_json(url, {"content": "true"}))
            jobs += [normalize_greenhouse(i, company.replace("-", " ").title()) for i in data.get("jobs", [])]
        for company in self.s.LEVER_COMPANIES:
            url = f"https://api.lever.co/v0/postings/{company}"
            data = self._cached(f"lever:{company}", lambda: self._get_json(url, {"mode": "json"}))
            jobs += [normalize_lever(i, company.replace("-", " ").title()) for i in (data or [])]
        # Company boards list ALL their jobs, so keep only relevant ones
        words = {w.lower() for k in keywords for w in re.findall(r"[a-zA-Z+#.]{2,}", k)} - {"developer", "engineer", "in", "and"}
        def relevant(job):
            hay = (job["title"] + " " + job["description"][:2000]).lower()
            return sum(1 for w in words if w in hay) >= 1
        return [j for j in jobs if relevant(j)][:30]

    @staticmethod
    def demo_jobs() -> list[dict]:
        with open(DATA_DIR / "sample_jobs.json", encoding="utf-8") as f:
            return [normalize_jsearch(i) for i in json.load(f)]

    # --- all sources together ---

    def _round(self, q: dict, where: str, profile: dict, status: dict, suffix: str = "") -> list[dict]:
        """Ask every configured source once, in parallel. Failures are noted in `status`."""
        remote = q["remote_only"]
        tasks = {}

        def failed_before(name: str) -> bool:
            # In the "all India" retry, skip a source that already failed (e.g. 429 limit
            # reached): calling it again would only waste time and free-plan calls.
            return bool(suffix) and status.get(name, "").startswith("error")

        with ThreadPoolExecutor(max_workers=5) as pool:
            if self.s.JSEARCH_API_KEY and not failed_before("JSearch"):
                tasks["JSearch" + suffix] = pool.submit(self.fetch_jsearch, q["what"], where, remote, self.s.JSEARCH_PAGES)
                if q["skills_query"]:
                    tasks["JSearch (skills)" + suffix] = pool.submit(self.fetch_jsearch, q["skills_query"], where, remote, 1)
            elif not suffix:
                status["JSearch"] = "skipped (no API key)"
            if self.s.ADZUNA_APP_ID and self.s.ADZUNA_APP_KEY and not failed_before("Adzuna"):
                tasks["Adzuna" + suffix] = pool.submit(self.fetch_adzuna, q["what"], where, remote)
            elif not suffix:
                status["Adzuna"] = "skipped (no API key)"
            if (self.s.GREENHOUSE_COMPANIES or self.s.LEVER_COMPANIES) and not suffix:
                kw = [q["what"]] + ([q["skills_query"]] if q["skills_query"] else []) + (profile.get("skills") or [])[:8]
                tasks["Company boards"] = pool.submit(self.fetch_boards, kw)

            found_all = []
            for name, future in tasks.items():
                try:
                    found = future.result()
                    found_all += found
                    status[name] = f"ok ({len(found)} jobs)"
                # Never log `exc` itself: its message contains the request URL, and
                # Adzuna's URL holds app_id and app_key. Log only the source and error type.
                except requests.HTTPError as exc:
                    code = exc.response.status_code if exc.response is not None else "?"
                    hint = (" - check your API key (or free test calls used up)" if code in (401, 403)
                            else " - API limit reached" if code == 429 else "")
                    status[name] = f"error: HTTP {code}{hint}"
                    log.warning("%s failed: HTTP %s", name, code)
                except Exception as exc:  # one broken source must not break the search
                    status[name] = f"error: {type(exc).__name__}"
                    log.warning("%s failed: %s", name, type(exc).__name__)
        return found_all

    def search(self, profile: dict, query: str | None = None, location: str | None = None,
               remote_only: bool = False) -> dict:
        q = build_queries(profile, query, location, remote_only)
        q["fallback_where"] = None
        status: dict[str, str] = {}

        if self.s.demo_mode:
            return {"jobs": self.demo_jobs(), "sources": {"demo": "ok"}, "query": q, "demo_mode": True}

        all_jobs = self._round(q, q["where"], profile, status)
        jobs = [j for j in dedupe(all_jobs) if j["title"] and j["apply"]["url"]]

        # Small city -> few results: also search the whole country
        small_city = q["where"] and q["where"].lower() not in ("india", "remote")
        if small_city and len(jobs) < self.s.MIN_RESULTS_BEFORE_FALLBACK:
            q["fallback_where"] = "India"
            all_jobs += self._round(q, "India", profile, status, suffix=" (all India)")
            jobs = [j for j in dedupe(all_jobs) if j["title"] and j["apply"]["url"]]

        # Not cut to MAX_JOBS here: the router ranks first, then keeps the best ones
        return {"jobs": jobs, "sources": status, "query": q, "demo_mode": False}
