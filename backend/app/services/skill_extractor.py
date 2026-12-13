"""
Step 2: find skills, experience, education, job titles and location in text.

How it works (simple and free, no AI needed here):
- We keep a list of known skills in data/skills.json, each with aliases
  (e.g. "React" = react / react.js / reactjs).
- We search the text for each alias as a whole word.
- Experience comes from phrases like "3 years of experience" or from
  date ranges like "Jan 2021 - Present" in the Experience section.
"""
import json
import logging
import re
from datetime import date
from functools import lru_cache

from app.config import DATA_DIR

log = logging.getLogger(__name__)

# Section headings we recognise in resumes
SECTION_HEADINGS = {
    "experience": [
        "experience", "work experience", "professional experience", "employment",
        "employment history", "work history", "internships", "internship", "career history",
    ],
    "education": ["education", "academic qualifications", "qualifications", "academics", "education details"],
    "skills": ["skills", "technical skills", "key skills", "core skills", "skill set", "technologies"],
    "projects": ["projects", "academic projects", "personal projects", "key projects"],
    "other": [
        "certifications", "certificates", "achievements", "awards", "summary", "profile",
        "objective", "career objective", "hobbies", "interests", "languages", "declaration",
        "personal details", "contact", "publications", "activities",
    ],
}

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH_RE = r"(jan|feb|mar|apr|may|jun|jul|aug|sept|sep|oct|nov|dec)[a-z]*\.?"
_DATE_RE = rf"(?:{_MONTH_RE}\s*[,']?\s*(\d{{4}}|\d{{2}})|(\d{{1,2}})[/\-.](\d{{4}})|((?:19|20)\d{{2}}))"
_PRESENT_RE = r"(present|current|currently|now|till date|today|ongoing)"
RANGE_RE = re.compile(
    rf"{_DATE_RE}\s*(?:-|–|—|to|till|until)\s*(?:{_DATE_RE}|{_PRESENT_RE})",
    re.IGNORECASE,
)
EXPLICIT_YEARS_RE = re.compile(
    r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)\b(?:\s*(?:of)?\s*(?:total\s+|work\s+|professional\s+|industry\s+|hands[- ]on\s+)?experience)",
    re.IGNORECASE,
)


@lru_cache(maxsize=1)
def _load_data() -> dict:
    with open(DATA_DIR / "skills.json", encoding="utf-8") as f:
        return json.load(f)


def _alias_pattern(alias: str) -> re.Pattern:
    # Whole-word match that also works for c++, c#, .net, node.js, ci/cd
    escaped = re.escape(alias.lower()).replace(r"\ ", r"[\s\-]+")
    return re.compile(rf"(?<![a-z0-9]){escaped}(?![a-z0-9+#])")


def _exact_pattern(spelling: str) -> re.Pattern:
    """Case-sensitive whole-word match, e.g. 'Excel' but not 'excel at'."""
    escaped = re.escape(spelling).replace(r"\ ", r"[\s\-]+")
    return re.compile(rf"(?<![A-Za-z0-9]){escaped}(?![A-Za-z0-9+#])")


@lru_cache(maxsize=1)
def _skill_patterns() -> list[tuple[str, list[re.Pattern], list[re.Pattern]]]:
    """For each skill: (name, lowercase patterns, exact-case patterns)."""
    data = _load_data()
    ambiguous = set(data.get("ambiguous_names", []))
    result = []
    for skill in data["skills"]:
        aliases = set(a.lower() for a in skill["aliases"])
        if skill["name"] not in ambiguous:
            aliases.add(skill["name"].lower())
        # Never match a single letter on its own (e.g. "C", "R")
        aliases = {a for a in aliases if len(a) > 1}
        exact = [_exact_pattern(e) for e in skill.get("exact_case", [])]
        result.append((skill["name"], [_alias_pattern(a) for a in sorted(aliases)], exact))
    return result


def known_skill_names() -> set[str]:
    return {name.lower() for name, _, _ in _skill_patterns()}


def extract_skills(text: str, extra: list[str] | None = None) -> list[str]:
    """
    Return known skills found in the text, in the order of the skills list.
    `extra` = the user's own skills that are not in skills.json (e.g. "Ladder Logic");
    they are searched for as whole words too, so they can count as matched.
    """
    lower = text.lower()
    found = []
    for name, patterns, exact in _skill_patterns():
        if any(p.search(lower) for p in patterns) or any(p.search(text) for p in exact):
            found.append(name)
    known = known_skill_names()
    for custom in extra or []:
        c = custom.strip()
        if len(c) > 1 and c.lower() not in known and c not in found and _alias_pattern(c.lower()).search(lower):
            found.append(c)
    return found


def canonical_skill(name: str) -> str:
    """Map a user-typed skill ('reactjs') to our standard name ('React') if we know it."""
    lower = name.strip().lower()
    for skill_name, patterns, exact in _skill_patterns():
        if (skill_name.lower() == lower or any(p.fullmatch(lower) for p in patterns)
                or any(p.fullmatch(name.strip()) for p in exact)):
            return skill_name
    return name.strip()


# ---------- sections ----------

def _heading_of(line: str) -> str | None:
    clean = re.sub(r"[^a-z &/]", "", line.lower()).strip()
    if not clean or len(clean.split()) > 4:
        return None
    for section, names in SECTION_HEADINGS.items():
        if clean in names:
            return section
    return None


def split_sections(text: str) -> dict[str, str]:
    """Split resume text into sections by headings. Text before any heading goes to 'header'."""
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in text.splitlines():
        heading = _heading_of(line)
        if heading:
            current = heading
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: "\n".join(v) for k, v in sections.items()}


# ---------- experience ----------

def _to_year(value: str) -> int:
    year = int(value)
    return year + 2000 if year < 100 else year


def _parse_date(groups: tuple, end: bool) -> tuple[int, int] | None:
    """groups = (month_name, year_after_month, month_num, year_after_num, year_only)."""
    month_name, year_a, month_num, year_b, year_only = groups
    if month_name and year_a:
        return _to_year(year_a), MONTHS[month_name.lower()]
    if month_num and year_b and 1 <= int(month_num) <= 12:
        return int(year_b), int(month_num)
    if year_only:
        return int(year_only), (12 if end else 1)
    return None


def _months_from_ranges(text: str, today: date) -> int:
    intervals = []
    for m in RANGE_RE.finditer(text):
        g = m.groups()
        start = _parse_date(g[0:5], end=False)
        if g[10]:  # "present"
            stop = (today.year, today.month)
        else:
            stop = _parse_date(g[5:10], end=True)
        if not start or not stop:
            continue
        s = start[0] * 12 + start[1]
        e = stop[0] * 12 + stop[1]
        if 1970 * 12 <= s <= e <= (today.year + 1) * 12:
            intervals.append((s, e))
    # Merge overlapping jobs so we don't count the same months twice.
    # Months are inclusive: Jan 2020 - Dec 2020 = 12 months.
    intervals.sort()
    total, cur_s, cur_e = 0, None, None
    for s, e in intervals:
        if cur_e is None or s > cur_e:
            if cur_e is not None:
                total += cur_e - cur_s + 1
            cur_s, cur_e = s, e
        else:
            cur_e = max(cur_e, e)
    if cur_e is not None:
        total += cur_e - cur_s + 1
    return total


def extract_experience_years(text: str, today: date | None = None) -> float:
    """Best guess of total work experience in years (0 for freshers)."""
    today = today or date.today()
    explicit = [float(x) for x in EXPLICIT_YEARS_RE.findall(text)]
    explicit = [x for x in explicit if 0 < x <= 45]
    if explicit:
        return round(max(explicit), 1)
    sections = split_sections(text)
    exp_text = sections.get("experience", "")
    months = _months_from_ranges(exp_text, today) if exp_text else 0
    return round(months / 12, 1)


# ---------- education, titles, location ----------

def extract_education(text: str) -> list[str]:
    lower = text.lower()
    found = []
    for degree in _load_data()["degrees"]:
        for pattern in degree["patterns"]:
            if re.search(rf"(?<![a-z]){pattern}(?![a-z])", lower):
                found.append(degree["name"])
                break
    return found


_TITLE_FIXES = [("Ui/Ux", "UI/UX"), ("Ios", "iOS"), (".Net", ".NET"), ("Ml ", "ML "), ("Ai ", "AI "),
                ("Nlp", "NLP"), ("Qa ", "QA "), ("Iot", "IoT"), ("Scada", "SCADA"), ("Devops", "DevOps"),
                ("Node.Js", "Node.js")]


def _pretty_title(title: str) -> str:
    out = title.title()
    for a, b in _TITLE_FIXES:
        out = out.replace(a, b)
    return out


def extract_job_titles(text: str) -> list[str]:
    """
    Job titles, most relevant first:
    1. titles in the Experience section, in the order they appear
       (resumes list the latest job first), then
    2. titles in the summary/header, then anywhere else.
    """
    sections = split_sections(text)
    areas = [sections.get("experience", ""), sections.get("header", ""), text]
    titles = _load_data()["job_titles"]

    ranked: list[tuple[int, int, str]] = []  # (area, position, title)
    for title in titles:
        pattern = _alias_pattern(title)
        for area_index, area in enumerate(areas):
            m = pattern.search(area.lower())
            if m:
                ranked.append((area_index, m.start(), title))
                break
    # At the same spot prefer the longer title ("Senior Software Engineer" over "Software Engineer")
    ranked.sort(key=lambda r: (r[0], r[1], -len(r[2])))

    result: list[str] = []
    for _, _, title in ranked:
        if not any(title in r.lower() for r in result):
            result.append(_pretty_title(title))
    return result[:5]


_LOCATION_LINE = re.compile(r"^\s*(location|address|city|current location|based in)\s*[:\-]", re.IGNORECASE)


def extract_location(text: str) -> str | None:
    """
    City from the top of the resume (contact area) or a 'Location:' / 'Address:' line.
    We do NOT search the whole resume: that would pick up a college or old job city.
    """
    lines = text.splitlines()
    header = split_sections(text).get("header", "")
    top = "\n".join(header.splitlines()[:15]) or "\n".join(lines[:8])
    labelled = "\n".join(line for line in lines if _LOCATION_LINE.search(line))
    for source in (labelled, top):
        lower = source.lower()
        for city in _load_data()["locations"]:
            if city != "remote" and _alias_pattern(city).search(lower):
                return city.title()
    return None


def build_profile(text: str) -> dict:
    """
    Everything we can learn from the resume text.
    Each part runs on its own: if one fails on an unusual resume, we log it and
    still return the other parts (the user can fill in the missing one).
    """
    parts = {
        "skills": (extract_skills, []),
        "experience_years": (extract_experience_years, 0),
        "education": (extract_education, []),
        "job_titles": (extract_job_titles, []),
        "location": (extract_location, None),
    }
    profile, failed = {}, []
    for field, (func, default) in parts.items():
        try:
            profile[field] = func(text)
        except Exception:
            log.exception("Could not extract %s from resume", field)
            profile[field] = default
            failed.append(field)
    profile["failed_fields"] = failed
    return profile
