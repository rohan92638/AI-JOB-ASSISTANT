"""POST /api/jobs/search : fetch jobs for a profile, rank them, return the best ones."""
from fastapi import APIRouter, Depends, Request

from app.config import settings
from app.deps import rate_limited
from app.schemas import SearchRequest, SearchResponse
from app.services.matcher import rank_jobs, skill_gap
from app.services.skill_extractor import canonical_skill

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.post("/search", response_model=SearchResponse, dependencies=[Depends(rate_limited)])
def search_jobs(body: SearchRequest, request: Request):
    profile = body.profile.model_dump()
    # Clean up skills the user typed by hand ("reactjs" -> "React"), drop duplicates
    seen, skills = set(), []
    for s in profile["skills"]:
        name = canonical_skill(s)
        if name and name.lower() not in seen:
            seen.add(name.lower())
            skills.append(name)
    profile["skills"] = skills

    fetcher = request.app.state.fetcher
    encoder = request.app.state.encoder

    result = fetcher.search(profile, body.query, body.location, body.remote_only)
    jobs = result["jobs"]
    if body.remote_only:
        jobs = [j for j in jobs if j["is_remote"]] or jobs  # keep something if no job says "remote"

    ranked = rank_jobs(jobs, profile, body.resume_text, encoder)[: settings.MAX_JOBS]
    return {
        "jobs": ranked,
        "total": len(ranked),
        "sources": result["sources"],
        "query": result["query"],
        "demo_mode": result["demo_mode"],
        "matcher": encoder.name,
        "skill_gap": skill_gap(ranked),
    }
