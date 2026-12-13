"""
Choose the best "Apply" link for a job.

Order of preference:
  1. The company's own career page (JSearch marks these with is_direct = true)
  2. A trusted job site: LinkedIn, Naukri, Indeed, Glassdoor
  3. Whatever default link the source gave us
"""
from urllib.parse import urlparse

TRUSTED_SITES = ["LinkedIn", "Naukri", "Indeed", "Glassdoor"]

# If a link points to one of these, it is a job board, not the company site
JOB_BOARD_DOMAINS = [
    "linkedin.", "naukri.", "indeed.", "glassdoor.", "monster", "foundit.", "shine.com",
    "timesjobs.", "internshala.", "adzuna.", "ziprecruiter.", "simplyhired.", "talent.com",
    "jooble.", "instahyre.", "wellfound.", "cutshort.", "apna.co", "hirist.", "iimjobs.",
    "workindia.", "freshersworld.", "careerjet.", "bebee.", "google.com",
]


def _domain(url: str) -> str:
    try:
        return urlparse(url).netloc.lower()
    except ValueError:
        return ""


def is_job_board(url: str) -> bool:
    domain = _domain(url)
    return any(board in domain for board in JOB_BOARD_DOMAINS)


def _valid(url: str | None) -> bool:
    return bool(url) and url.startswith(("http://", "https://"))


def choose_apply_link(options: list[dict], default_link: str | None, default_publisher: str | None) -> dict:
    """
    options: [{"publisher": "LinkedIn", "url": "...", "is_direct": False}, ...]
    Returns {"url", "label", "is_company_site", "other_links": [{"publisher","url"}]}.
    """
    clean = []
    seen = set()
    for opt in options:
        url = opt.get("url")
        if not _valid(url) or url in seen:
            continue
        seen.add(url)
        clean.append({
            "publisher": (opt.get("publisher") or _domain(url) or "Job post").strip(),
            "url": url,
            # Trust the source's flag, but double-check it is not a job board
            "is_direct": bool(opt.get("is_direct")) and not is_job_board(url),
        })

    if _valid(default_link) and default_link not in seen:
        clean.append({
            "publisher": (default_publisher or _domain(default_link) or "Job post").strip(),
            "url": default_link,
            "is_direct": False,
        })

    best = None
    label = None
    # 1. company career page
    for opt in clean:
        if opt["is_direct"]:
            best, label = opt, "Company Career Page"
            break
    # 2. trusted job sites, in order
    if best is None:
        for site in TRUSTED_SITES:
            for opt in clean:
                if site.lower() in opt["publisher"].lower() or site.lower() in _domain(opt["url"]):
                    best, label = opt, site
                    break
            if best:
                break
    # 3. fallback
    if best is None and clean:
        best = clean[-1] if _valid(default_link) else clean[0]
        label = best["publisher"]

    if best is None:
        return {"url": None, "label": None, "is_company_site": False, "other_links": []}

    others = [{"publisher": o["publisher"], "url": o["url"]} for o in clean if o["url"] != best["url"]]
    return {
        "url": best["url"],
        "label": label,
        "is_company_site": best["is_direct"],
        "other_links": others[:5],
    }
