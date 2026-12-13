# AI Resume-Based Job Finder

Upload a resume (PDF/DOCX) → the app reads your skills, experience and education →
fetches real job openings (JSearch / Google for Jobs, Adzuna, company career boards) →
ranks them with the **all-MiniLM-L6-v2** model → shows match %, matched and missing skills,
and an **Apply** button that goes to the company's own career page when possible.

No sign-up or login. Saved jobs live in your browser.

```
AI JOB ASSISTANT/
  backend/    Python + FastAPI + all-MiniLM-L6-v2
  frontend/   React (Vite) + Tailwind CSS
  venv/       your Python virtual environment
```

> **New here?** See **[RUNNING.md](RUNNING.md)** for a step-by-step guide to running the
> backend and frontend, with checks and fixes for common problems.

---

## 1. First-time setup (Windows, VS Code terminal)

You need **Python 3.10+** (your `venv` already has it) and **Node.js 18+** (`node -v` to check;
get it from https://nodejs.org if missing). Space needed: about 2 GB.

### Backend
```powershell
# from the AI JOB ASSISTANT folder
venv\Scripts\activate
cd backend
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
copy .env.example .env
```
> If PowerShell blocks `activate`, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### Frontend (second terminal)
```powershell
cd frontend
npm install
```

## 2. Run it

Terminal 1 (backend):
```powershell
venv\Scripts\activate
cd backend
uvicorn app.main:app --reload
```
The first start downloads the MiniLM model (~90 MB) once. API docs: http://localhost:8000/docs

Terminal 2 (frontend):
```powershell
cd frontend
npm run dev
```
Open **http://localhost:5173** and upload a resume.

Or just double-click `start-backend.bat` and `start-frontend.bat`.

## 3. Demo mode vs. real jobs

With no API keys the app runs in **demo mode** (12 sample jobs from made-up companies) so you
can test everything right away. For real jobs, put keys in `backend/.env`:

| Source | Where to get a key | What it covers |
|---|---|---|
| JSearch | https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch (or search "JSearch" on RapidAPI) → Subscribe to the free Basic plan → copy `X-RapidAPI-Key` | Google for Jobs: LinkedIn, Indeed, Glassdoor, Naukri (some), company sites |
| Adzuna | https://developer.adzuna.com/signup | India job ads |
| Greenhouse / Lever | No key. Add board names, e.g. `GREENHOUSE_COMPANIES=groww` or `LEVER_COMPANIES=meesho` | Jobs straight from company career pages |

Restart the backend after editing `.env`. Searches are cached for 6 hours to save your free quota.

LinkedIn, Naukri and Internshala have no public job-search API, and scraping them breaks their
terms, so: LinkedIn/Indeed/Naukri jobs come **through JSearch**, and Internshala gets a
**"Search on Internshala"** button.

## 4. Run the tests

```powershell
# backend (all tests should pass)
venv\Scripts\activate
cd backend
pytest -q

# frontend
cd frontend
npm test
```

## 5. How matching works

```
fit     = 70% meaning similarity (all-MiniLM-L6-v2, cosine)  +  30% skill overlap
match % = fit x experience factor
```
- **Skills** come from `backend/app/data/skills.json` (whole words, with aliases like
  "reactjs" = React). Words that are also normal English (Excel, Swift, Oracle, Spark, SAP, ML)
  only count when written like the tool name. Skills you add yourself that aren't in the list
  (e.g. "Ladder Logic") are also looked for in job descriptions.
- **Experience factor**: 1.0 when you have the years the job asks for; 0.15 less per missing
  year (minimum 0.5); 0.7 for internships if you have 3+ years. The card says why
  ("Needs 5+ yrs (you have 2)").
- **Search title** = your latest job title (first one in your Experience section).
- **Small cities**: if fewer than 10 jobs are found, the app also searches all of India.
- **Skills to learn next** = the missing skills that appear most in your top 20 matches.

### Calibrate the match % (do this once, with real API keys)
After 2-3 real searches in the app:
```powershell
venv\Scripts\activate
cd backend
python scripts\calibrate.py "C:\path\to\your_resume.pdf"
```
It prints how the model scores your resume against real jobs and suggests
`MATCH_SIM_LOW` / `MATCH_SIM_HIGH` values. Put them in `backend/.env` and restart the backend.

## 6. Deploy (free tiers)

**Backend → Render** (Docker): push the repo to GitHub → Render → *New Web Service* → root
directory `backend` → environment *Docker* → add your `.env` values as environment variables
→ set `CORS_ORIGINS` to your Vercel URL. Render's free plan has 512 MB RAM; MiniLM fits, but the
first request after the service sleeps is slow.

**Frontend → Vercel**: import the repo → root directory `frontend` → add env var
`VITE_API_URL=https://<your-backend>.onrender.com` → deploy.

## 7. OneDrive note

This folder is inside OneDrive. `frontend/node_modules` and `venv` contain thousands of files,
which makes OneDrive slow and can lock files while `npm install` runs. OneDrive can't
exclude single folders reliably, so the best fix is moving the project out of OneDrive,
e.g. to `C:\Projects\AI JOB ASSISTANT` (then recreate the venv there:
`python -m venv venv`). If you keep it here, pause OneDrive syncing while installing.

## 8. Privacy

- The resume file is read in memory and never saved on the server.
- Only job search results are cached (`backend/job_cache.sqlite3`).
- Your profile and saved jobs stay in your browser; **Clear my data** deletes them.
- Each IP may make 10 uploads and 10 searches per minute (change `RATE_LIMIT_PER_MINUTE`).
