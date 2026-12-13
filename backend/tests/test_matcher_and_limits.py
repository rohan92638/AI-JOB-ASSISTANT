from app.services.matcher import SimpleEncoder, experience_fit, rank_jobs, scale_similarity, skill_gap
from app.services.rate_limit import RateLimiter, client_ip


def _job(title, desc):
    return {"title": title, "description": desc, "apply": {"url": "https://x.com"}}


PROFILE = {"skills": ["Python", "FastAPI", "Docker"], "job_titles": ["Python Developer"], "experience_years": 3}


def test_relevant_job_ranks_first():
    jobs = [
        _job("Chartered Accountant", "Audit, taxation, Tally and GST filing for clients."),
        _job("Python Developer", "Build APIs with Python, FastAPI and Docker. Kubernetes is a plus."),
    ]
    ranked = rank_jobs(jobs, PROFILE, "Python developer building FastAPI services in Docker", SimpleEncoder())
    assert ranked[0]["title"] == "Python Developer"
    top = ranked[0]
    assert set(top["matched_skills"]) == {"Python", "FastAPI", "Docker"}
    assert top["missing_skills"] == ["Kubernetes"]
    assert 0 <= top["match_score"] <= 100
    assert top["match_score"] > ranked[1]["match_score"]


def test_job_without_known_skills_uses_semantic_only():
    ranked = rank_jobs([_job("Helper", "Friendly person needed")], PROFILE, "text", SimpleEncoder())
    assert ranked[0]["skill_score"] is None


def test_empty_jobs():
    assert rank_jobs([], PROFILE, "", SimpleEncoder()) == []


def test_skill_gap_counts_missing_skills():
    jobs = [{"missing_skills": ["AWS", "Kubernetes"]}, {"missing_skills": ["AWS"]}]
    assert skill_gap(jobs) == [{"skill": "AWS", "jobs": 2}, {"skill": "Kubernetes", "jobs": 1}]


def test_rate_limiter():
    rl = RateLimiter(2, 60)
    assert rl.allow("ip", now=0)
    assert rl.allow("ip", now=1)
    assert not rl.allow("ip", now=2)
    assert rl.allow("other-ip", now=2)
    assert rl.allow("ip", now=61)  # first call expired


def test_client_ip_behind_proxy():
    assert client_ip({"x-forwarded-for": "1.2.3.4, 10.0.0.1"}, "10.0.0.1") == "1.2.3.4"
    assert client_ip({}, "127.0.0.1") == "127.0.0.1"


def test_experience_fit():
    assert experience_fit({"title": "Python Developer", "experience_months": 24}, 3) == (1.0, None)
    factor, note = experience_fit({"title": "Python Developer", "experience_months": 96}, 1)
    assert factor == 0.5 and "Needs 8+ yrs" in note
    factor, _ = experience_fit({"title": "Python Developer", "experience_months": 36}, 2)
    assert factor == 0.85
    assert experience_fit({"title": "Senior Engineer", "experience_months": None}, 1)[0] < 1
    assert experience_fit({"title": "Software Intern"}, 5)[0] == 0.7
    assert experience_fit({"title": "Software Intern"}, 0) == (1.0, None)
    assert experience_fit({"title": "Developer", "experience_months": None}, 0) == (1.0, None)


def test_experience_lowers_rank_for_fresher():
    jobs = [
        {**_job("Senior Python Developer", "Python FastAPI Docker. 8+ years of experience"), "experience_months": 96},
        {**_job("Python Developer", "Python FastAPI Docker. Freshers welcome"), "experience_months": 0},
    ]
    fresher = {**PROFILE, "experience_years": 0}
    ranked = rank_jobs(jobs, fresher, "Python FastAPI Docker developer", SimpleEncoder())
    assert ranked[0]["title"] == "Python Developer"
    assert ranked[1]["experience_note"].startswith("Needs 8+ yrs")


def test_custom_skill_counts_as_matched():
    profile = {"skills": ["Ladder Logic"], "job_titles": [], "experience_years": 2}
    ranked = rank_jobs([_job("PLC Engineer", "Write ladder logic for PLC panels")], profile, "", SimpleEncoder())
    assert "Ladder Logic" in ranked[0]["matched_skills"]


def test_scale_similarity():
    assert scale_similarity(0.15, 0.15, 0.70) == 0
    assert scale_similarity(0.70, 0.15, 0.70) == 1
    assert round(scale_similarity(0.425, 0.15, 0.70), 2) == 0.5
    assert scale_similarity(0.9, 0.15, 0.70) == 1
