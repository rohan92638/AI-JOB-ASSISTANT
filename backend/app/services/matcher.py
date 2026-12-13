"""
Step 4: score how well each job matches the resume.

fit score     = 70% "meaning" similarity (all-MiniLM-L6-v2)
              + 30% skill overlap (job skills the user has)
match %       = fit score x experience factor (1.0 if your experience fits,
                down to 0.5 if the job needs much more, or is far too junior)

If a job description mentions no skills we know, the fit score is 100% meaning similarity.
"""
import hashlib
import logging
import re

import numpy as np

from app.services.skill_extractor import extract_skills, known_skill_names

log = logging.getLogger(__name__)

SEMANTIC_WEIGHT = 0.7
SKILL_WEIGHT = 0.3

# Raw cosine similarity is stretched from [sim_low, sim_high] to 0-100%.
# Each encoder has its own range. For MiniLM the range comes from settings
# (MATCH_SIM_LOW / MATCH_SIM_HIGH). Run `python scripts/calibrate.py` to measure
# good values on real jobs.


class MiniLMEncoder:
    """Wraps sentence-transformers all-MiniLM-L6-v2. Loaded ONCE at server start."""

    def __init__(self, model_name: str, sim_low: float = 0.15, sim_high: float = 0.70):
        from sentence_transformers import SentenceTransformer  # heavy import, only when used
        log.info("Loading model %s (first time downloads ~90 MB)...", model_name)
        self.model = SentenceTransformer(model_name, device="cpu")
        self.name = "all-MiniLM-L6-v2"
        self.sim_low, self.sim_high = sim_low, sim_high

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.asarray(self.model.encode(texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False))


class SimpleEncoder:
    """
    Fallback without AI: counts words (hashed into 1024 slots).
    Used in tests, or if MiniLM can't be loaded. Fast but less smart.
    """
    name = "simple-word-match"
    DIM = 1024
    sim_low, sim_high = 0.05, 0.60

    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.DIM), dtype=np.float32)
        for i, text in enumerate(texts):
            for word in re.findall(r"[a-z0-9+#.]{2,}", text.lower()):
                h = int(hashlib.md5(word.encode()).hexdigest(), 16) % self.DIM
                out[i, h] += 1.0
            norm = np.linalg.norm(out[i])
            if norm:
                out[i] /= norm
        return out


def load_encoder(mode: str, model_name: str, sim_low: float = 0.15, sim_high: float = 0.70):
    if mode == "simple":
        return SimpleEncoder()
    try:
        return MiniLMEncoder(model_name, sim_low, sim_high)
    except Exception as exc:
        log.error("Could not load %s (%s). Falling back to simple matching.", model_name, exc)
        return SimpleEncoder()


def resume_to_text(profile: dict, resume_text: str) -> str:
    """Short, focused text for the model (MiniLM reads only ~256 words)."""
    parts = [
        "Job titles: " + ", ".join(profile.get("job_titles") or []),
        "Skills: " + ", ".join(profile.get("skills") or []),
        f"Experience: {profile.get('experience_years') or 0} years",
        (resume_text or "")[:1200],
    ]
    return "\n".join(p for p in parts if p.strip())


def job_to_text(job: dict, job_skills: list[str]) -> str:
    return f"{job['title']}\nSkills: {', '.join(job_skills)}\n{(job.get('description') or '')[:1200]}"


def scale_similarity(sim: float, low: float, high: float) -> float:
    if high <= low:
        return float(min(1.0, max(0.0, sim)))
    return float(min(1.0, max(0.0, (sim - low) / (high - low))))


_SENIOR_TITLE = re.compile(r"\b(senior|sr\.?|lead|principal|staff|architect|head|manager)\b", re.IGNORECASE)
_JUNIOR_TITLE = re.compile(r"\b(intern|internship|trainee|apprentice|fresher|graduate)\b", re.IGNORECASE)


def experience_fit(job: dict, user_years: float) -> tuple[float, str | None]:
    """
    Returns (factor 0.5-1.0, short note for the user or None).
    - Job needs more years than you have: -0.15 per missing year (min 0.5)
    - Internship/trainee role but you have 3+ years: 0.7
    """
    user_years = max(0.0, float(user_years or 0))
    months = job.get("experience_months")
    title = job.get("title") or ""
    if months is None and _SENIOR_TITLE.search(title):
        months = 60  # senior titles usually mean 5+ years
    if _JUNIOR_TITLE.search(title) or job.get("employment_type") == "INTERN":
        if user_years >= 3:
            return 0.7, "Entry-level role: you may be overqualified"
        return 1.0, None
    if months is None:
        return 1.0, None
    need = months / 12
    if user_years >= need:
        return 1.0, None
    gap = need - user_years
    factor = max(0.5, 1.0 - 0.15 * gap)
    need_text = f"{need:g}+ yrs" if need >= 1 else f"{months} months"
    return round(factor, 2), f"Needs {need_text} (you have {user_years:g})"


def rank_jobs(jobs: list[dict], profile: dict, resume_text: str, encoder) -> list[dict]:
    """Add match_score, semantic_score, skill_score, experience info, matched/missing skills; sort best first."""
    if not jobs:
        return []
    user_skill_list = profile.get("skills") or []
    user_skills = {s.lower(): s for s in user_skill_list}
    known = known_skill_names()
    custom = [s for s in user_skill_list if s.lower() not in known]  # skills the user typed that we don't know
    user_years = profile.get("experience_years") or 0

    job_skill_lists = [extract_skills(j["title"] + "\n" + (j.get("description") or ""), extra=custom) for j in jobs]
    texts = [resume_to_text(profile, resume_text)] + [job_to_text(j, s) for j, s in zip(jobs, job_skill_lists)]
    vectors = encoder.encode(texts)
    resume_vec, job_vecs = vectors[0], vectors[1:]
    sims = job_vecs @ resume_vec  # vectors are normalised, so dot product = cosine similarity
    low, high = getattr(encoder, "sim_low", 0.15), getattr(encoder, "sim_high", 0.70)

    ranked = []
    for job, skills, sim in zip(jobs, job_skill_lists, sims):
        matched = [s for s in skills if s.lower() in user_skills]
        missing = [s for s in skills if s.lower() not in user_skills]
        semantic = scale_similarity(float(sim), low, high)
        if skills:
            skill_score = len(matched) / len(skills)
            fit = SEMANTIC_WEIGHT * semantic + SKILL_WEIGHT * skill_score
        else:
            skill_score = None
            fit = semantic
        exp_factor, exp_note = experience_fit(job, user_years)
        ranked.append({
            **job,
            "match_score": round(fit * exp_factor * 100),
            "semantic_score": round(semantic * 100),
            "skill_score": None if skill_score is None else round(skill_score * 100),
            "raw_similarity": round(float(sim), 4),
            "experience_factor": exp_factor,
            "experience_note": exp_note,
            "matched_skills": matched,
            "missing_skills": missing[:10],
        })
    ranked.sort(key=lambda j: j["match_score"], reverse=True)
    return ranked


def skill_gap(ranked_jobs: list[dict], top_n: int = 20, limit: int = 8) -> list[dict]:
    """Most common missing skills among the best jobs = what to learn next."""
    counts: dict[str, int] = {}
    for job in ranked_jobs[:top_n]:
        for s in job.get("missing_skills", []):
            counts[s] = counts.get(s, 0) + 1
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"skill": s, "jobs": n} for s, n in ordered[:limit]]
