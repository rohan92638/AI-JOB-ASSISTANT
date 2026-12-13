from datetime import date

from app.services.resume_parser import extract_text
from app.services.skill_extractor import (
    build_profile, canonical_skill, extract_education, extract_experience_years, extract_job_titles,
    extract_location, extract_skills,
)
from tests.conftest import FIXTURES

TODAY = date(2026, 12, 1)


def test_skills_found_with_aliases():
    skills = extract_skills("Worked with ReactJS, node.js, C++, C#, .NET and CI/CD. Also YOLOv8.")
    for s in ["React", "Node.js", "C++", "C#", ".NET", "CI/CD", "YOLO"]:
        assert s in skills


def test_no_false_matches_inside_words():
    skills = extract_skills("I am an excellent javascript person, interested in restaurants.")
    assert "JavaScript" in skills
    assert "Java" not in skills
    assert "REST API" not in skills


def test_single_letters_do_not_match():
    assert "C" not in extract_skills("Grade C in school. Section R.")
    assert "C" in extract_skills("Strong in C programming")


def test_explicit_years_of_experience():
    assert extract_experience_years("I have 4+ years of experience in Python.", TODAY) == 4.0
    assert extract_experience_years("Over 2.5 yrs experience", TODAY) == 2.5


def test_experience_from_date_ranges_ignores_education():
    text = (
        "Experience\nEngineer\nJan 2022 - Present\nDeveloper\nJun 2020 - Dec 2021\n"
        "Education\nB.Tech 2016 - 2020"
    )
    # Jun 2020 -> Dec 2021 = 18 months, Jan 2022 -> Dec 2026 = 59 months  => ~6.4 years
    years = extract_experience_years(text, TODAY)
    assert 6.0 <= years <= 6.6


def test_overlapping_jobs_not_double_counted():
    text = "Experience\nJan 2020 - Dec 2021\nJun 2021 - Dec 2021"
    assert extract_experience_years(text, TODAY) == 2.0


def test_fresher_has_zero_experience():
    assert extract_experience_years("Education\nB.Tech 2021 - 2025\nSkills\nPython", TODAY) == 0


def test_education():
    assert extract_education("B.Tech in CSE, then M.Tech and an MBA") == ["M.Tech", "MBA", "B.Tech"]


def test_canonical_skill():
    assert canonical_skill("reactjs") == "React"
    assert canonical_skill("  Python ") == "Python"
    assert canonical_skill("Underwater Basket Weaving") == "Underwater Basket Weaving"


def test_full_profile_from_sample_resume():
    text = extract_text("cv.pdf", (FIXTURES / "sample_resume.pdf").read_bytes())
    p = build_profile(text)
    for s in ["Python", "FastAPI", "Django", "Computer Vision", "YOLO", "PyTorch", "Docker", "PostgreSQL", "MQTT"]:
        assert s in p["skills"], s
    assert p["location"] == "Bangalore"
    assert "B.Tech" in p["education"]
    assert "Software Engineer" in p["job_titles"]
    assert p["experience_years"] >= 4  # Jun 2020 -> today


def test_ambiguous_words_need_exact_case():
    skills = extract_skills("I excel at teamwork. Payments via SWIFT. 5 ml sample. Worked at Oracle as a cook.")
    for s in ["Excel", "Swift", "Machine Learning", "Oracle"]:
        assert s not in skills, s
    skills = extract_skills("Tools: Excel, Swift, ML models, Oracle DB, Spark, SAP")
    for s in ["Excel", "Swift", "Machine Learning", "Oracle", "Apache Spark", "SAP"]:
        assert s in skills, s


def test_custom_skills_are_matched_as_whole_words():
    assert "Ladder Logic" in extract_skills("Experience with ladder logic and HMI", extra=["Ladder Logic"])
    assert "HMI" not in extract_skills("SHMIT", extra=["HMI"])
    # known skills passed as extra are not duplicated
    assert extract_skills("python", extra=["Python"]).count("Python") == 1


def test_latest_job_title_comes_first():
    text = (
        "Rahul\nSummary\nTrainee turned engineer\nExperience\nData Scientist - Acme\nJan 2023 - Present\n"
        "Data Analyst - Beta\n2020 - 2022\nGraduate Engineer Trainee - Gamma\n2019 - 2020\n"
    )
    titles = extract_job_titles(text)
    assert titles[0] == "Data Scientist"
    assert titles.index("Data Analyst") < titles.index("Graduate Engineer Trainee")


def test_location_only_from_contact_area_or_label():
    text = "Rahul\nrahul@example.com\nSkills\nPython\nEducation\nB.Tech, College in Chennai\n" + "Line\n" * 20
    assert extract_location(text) is None  # Chennai is the college city, not where Rahul lives
    assert extract_location("Rahul\nSkills\nPython\nPersonal Details\nAddress: 12 MG Road, Pune") == "Pune"
    assert extract_location("Rahul | Hyderabad | rahul@example.com\nSkills\nPython") == "Hyderabad"


def test_two_column_pdf_reads_columns_in_order():
    text = extract_text("cv.pdf", (FIXTURES / "two_column_resume.pdf").read_bytes())
    lines = text.splitlines()
    # Left column (skills) must come before the right column (experience), not mixed per line
    assert lines.index("Marathi") < lines.index("Experience")
    p = build_profile(text)
    assert p["job_titles"][0] == "Data Analyst"
    assert p["location"] == "Pune"
    assert 8 <= extract_experience_years(text, TODAY) <= 8.6


def test_one_failing_part_does_not_break_profile(monkeypatch):
    import app.services.skill_extractor as se

    def boom(text):
        raise ValueError("unusual resume")

    monkeypatch.setattr(se, "extract_experience_years", boom)
    p = se.build_profile("Python developer in Pune\nSkills\nPython")
    assert p["experience_years"] == 0
    assert p["failed_fields"] == ["experience_years"]
    assert "Python" in p["skills"]
