"""
Measure how all-MiniLM-L6-v2 scores YOUR resume against real jobs, and suggest
MATCH_SIM_LOW / MATCH_SIM_HIGH for backend/.env.

Why: the model gives a raw "cosine similarity" (roughly 0.0 - 0.8). We stretch a
range of it to 0-100%. If the range is wrong, every job looks like 30% or 95%.

Run from the backend folder (venv active):
    python scripts/calibrate.py path\\to\\your_resume.pdf

It uses jobs saved in the search cache (job_cache.sqlite3), so do 2-3 real
searches in the app first. Without cached jobs it falls back to the demo jobs.
"""
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402

from app.config import settings  # noqa: E402
from app.services.job_fetcher import normalize_adzuna, normalize_jsearch  # noqa: E402
from app.services.matcher import MiniLMEncoder, job_to_text, resume_to_text  # noqa: E402
from app.services.resume_parser import extract_text  # noqa: E402
from app.services.skill_extractor import build_profile, extract_skills  # noqa: E402


def cached_jobs() -> list[dict]:
    path = Path(settings.CACHE_DB_PATH)
    if not path.exists():
        return []
    jobs = []
    with sqlite3.connect(path) as conn:
        for key, value in conn.execute("SELECT key, value FROM cache"):
            data = json.loads(value)
            if key.startswith("jsearch:"):
                jobs += [normalize_jsearch(i) for i in data.get("data") or []]
            elif key.startswith("adzuna:"):
                jobs += [normalize_adzuna(i) for i in data.get("results") or []]
    return jobs


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    resume_path = Path(sys.argv[1])
    text = extract_text(resume_path.name, resume_path.read_bytes())
    profile = build_profile(text)

    jobs = cached_jobs()
    source = "your cached searches"
    if len(jobs) < 10:
        from app.services.job_fetcher import JobFetcher  # demo jobs
        jobs = JobFetcher.demo_jobs()
        source = "demo jobs (do some real searches for a better result)"

    seen, unique = set(), []
    for j in jobs:
        if j["id"] not in seen:
            seen.add(j["id"])
            unique.append(j)

    encoder = MiniLMEncoder(settings.MODEL_NAME)
    texts = [resume_to_text(profile, text)] + [
        job_to_text(j, extract_skills(j["title"] + "\n" + (j.get("description") or ""))) for j in unique
    ]
    vecs = encoder.encode(texts)
    sims = vecs[1:] @ vecs[0]
    order = np.argsort(-sims)

    print(f"\nResume: {resume_path.name}   Jobs: {len(unique)} from {source}\n")
    print("Raw similarity  Job")
    rows = list(order) if len(order) <= 15 else list(order[:10]) + [None] + list(order[-5:])
    for i in rows:
        if i is None:
            print("   ...")
            continue
        print(f"   {sims[i]:.3f}       {unique[i]['title']} - {unique[i]['company']}")

    low = float(np.percentile(sims, 10))
    high = float(np.percentile(sims, 97))
    low, high = round(low * 20) / 20, round(high * 20) / 20  # round to 0.05
    if high - low < 0.2:
        high = low + 0.2
    print(f"\nCurrent: MATCH_SIM_LOW={settings.MATCH_SIM_LOW}  MATCH_SIM_HIGH={settings.MATCH_SIM_HIGH}")
    print(f"Suggested (put in backend/.env, then restart the backend):")
    print(f"   MATCH_SIM_LOW={low:.2f}")
    print(f"   MATCH_SIM_HIGH={high:.2f}")
    print("Check: the top jobs above should be ones you would really apply to.\n")


if __name__ == "__main__":
    main()
