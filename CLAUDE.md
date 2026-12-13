# Project: AI Resume-Based Job Finder

## What it is
A web app where a user uploads a resume (PDF/DOCX). The app extracts skills, experience,
education, job titles and location; fetches matching job openings from legal job-data APIs;
ranks them with all-MiniLM-L6-v2; and shows title, company, location, salary, posted date,
description, match %, matched/missing skills and an Apply link (company career page first).
No sign-up or login anywhere.

## Why
Job seekers waste hours across many sites. Upload once, see the best-fitting jobs and the
skills you're missing. Also a learning/portfolio project: code must stay clean, commented
and beginner-readable.

## Rules
- Never scrape LinkedIn, Naukri, Indeed or Internshala. Use JSearch, Adzuna, Greenhouse/Lever.
- Never store resumes on the server. Only job search results are cached (SQLite).
- Never commit API keys. Keys live in backend/.env; placeholders in .env.example.
- Tests use mock/sample data and MATCHER_MODE=simple. They never call real APIs.
- Load the MiniLM model once at startup (FastAPI lifespan).
- One failing job source must never break a search.
- Ask the user before big changes to structure, stack or requirements.

## Apply link order
1. Company career page (JSearch apply_options with is_direct=true, not a job-board domain)
2. LinkedIn, Naukri, Indeed, Glassdoor (in that order)
3. Source's default link
Other links are shown as "Also on: ...". Internshala gets a "Search on Internshala" button.

## Matching
match % = 0.7 x scaled MiniLM cosine similarity + 0.3 x skill overlap
(semantic only when a job mentions no known skills). See backend/app/services/matcher.py.

## Stack
| Part | Tech |
|---|---|
| Frontend | React 18 (Vite 5) + Tailwind CSS 3, localStorage for profile/saved jobs |
| Backend | Python 3.10+ + FastAPI |
| Resume parsing | pdfplumber, python-docx |
| Skill extraction | skills.json + whole-word regex (aliases) |
| Jobs | JSearch (RapidAPI), Adzuna, Greenhouse, Lever (requests) |
| Matching | sentence-transformers all-MiniLM-L6-v2 (CPU) |
| Cache | SQLite (stdlib sqlite3) |
| Rate limit | in-memory per-IP limiter (app/services/rate_limit.py) |
| Tests | pytest, Vitest |
| Deploy | Render (Docker backend), Vercel (frontend) |

## Structure
- backend/app/main.py: app, CORS, lifespan, /api/health
- backend/app/routers/resume.py: POST /api/resume/upload
- backend/app/routers/jobs.py: POST /api/jobs/search
- backend/app/services/: resume_parser, skill_extractor, job_fetcher, apply_links, matcher, cache, rate_limit
- backend/app/data/: skills.json, sample_jobs.json (demo mode)
- frontend/src/: App.jsx, api.js, components/, lib/ (jobUtils, storage)

## Commands
- Backend: `venv\Scripts\activate` → `cd backend` → `uvicorn app.main:app --reload` / `pytest -q`
- Frontend: `cd frontend` → `npm run dev` / `npm test` / `npm run build`

## Features
MVP: upload + validation, profile extraction, editable profile, search (JSearch + Adzuna),
dedupe, MiniLM ranking, results with apply links, filters/sort, caching, rate limiting.
Extra: saved jobs + status tracker (localStorage), CSV export, Greenhouse/Lever boards,
skill-gap suggestions, Clear my data, demo mode.
