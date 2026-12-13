# How to Run the Backend and Frontend

This guide shows how to run **AI Job Assistant** on your own computer, step by step.
It works whether you just cloned the project from GitHub or already have it set up.

| Part | Tech | Runs at |
|---|---|---|
| Backend | Python + FastAPI | http://localhost:8000 |
| Frontend | React + Vite | http://localhost:5173 |

You need **two terminals**: one for the backend, one for the frontend. Start the backend first.

---

## 1. What you need

| Tool | Version | Check with | Get it from |
|---|---|---|---|
| Python | 3.10 or newer | `python --version` | https://www.python.org/downloads/ |
| Node.js | 18 or newer | `node -v` | https://nodejs.org |
| Git | any | `git --version` | https://git-scm.com |

You also need about **2 GB of free space** (mostly PyTorch for the AI model).

---

## 2. First-time setup (only once)

### 2.1 Get the code
```powershell
git clone https://github.com/rohan92638/AI-JOB-ASSISTANT.git
cd AI-JOB-ASSISTANT
```
Already have the folder? Just open it in VS Code and skip this step.

### 2.2 Backend setup
Run these from the **project folder** (the one that has `backend` and `frontend` in it):

```powershell
# 1. Create the virtual environment (skip if the venv folder already exists)
python -m venv venv

# 2. Turn it on. Your prompt now starts with (venv)
venv\Scripts\activate

# 3. Install packages (takes 5-10 minutes the first time)
cd backend
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt

# 4. Create your settings file from the template
copy .env.example .env
```

> **Windows shortcut:** after step 1, double-click `setup-backend.bat`. It does steps 2-4
> and runs the tests for you.

> **"Running scripts is disabled on this system"?** Run this once, then try `activate` again:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### 2.3 Frontend setup
Open a **second terminal**, then from the project folder:
```powershell
cd frontend
npm install
```

### 2.4 API keys (optional)
With no keys, the app runs in **demo mode** with sample jobs. Every sample company has
"(Demo)" in its name. To get **real jobs**, add keys to `backend\.env`:

| Setting in `.env` | Where to get it |
|---|---|
| `JSEARCH_API_KEY` | https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch → subscribe to the free Basic plan → copy `X-RapidAPI-Key` |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | https://developer.adzuna.com/signup → Dashboard → API Access Details |
| `GREENHOUSE_COMPANIES`, `LEVER_COMPANIES` | No key needed. Board names, e.g. `groww` or `meesho` (see the comments in `.env.example`) |

**Easiest and safest way (Windows):** double-click `set-api-keys.bat`. It asks for each key
with hidden typing and saves it into `backend\.env`.

> **Keep keys secret.** `backend\.env` is in `.gitignore`, so Git never uploads it.
> Never paste keys into code, chats, screenshots or `.env.example`.

---

## 3. Run the app (every time)

### Terminal 1: Backend
```powershell
venv\Scripts\activate
cd backend
uvicorn app.main:app --reload
```
Wait until you see:
```
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000
```
The first start downloads the MiniLM model (about 90 MB) once, so it takes longer.

### Terminal 2: Frontend
```powershell
cd frontend
npm run dev
```
Wait until you see:
```
  VITE v5.x  ready in ...
  ➜  Local:   http://localhost:5173/
```

### Open the app
Go to **http://localhost:5173**, upload a resume (PDF or DOCX) and click search.

> **Windows shortcut:** double-click `start-backend.bat`, then `start-frontend.bat`.

---

## 4. Check that it works

| Check | Open this | You should see |
|---|---|---|
| Backend is up | http://localhost:8000/api/health | `"status": "ok"` |
| Real jobs (not demo) | same link | `"demo_mode": false` |
| API docs | http://localhost:8000/docs | Interactive API page |
| Frontend | http://localhost:5173 | The upload page |

After a search, the results show which sources worked, e.g. `JSearch: ok (19 jobs)`.

---

## 5. Stop the app

Press **Ctrl + C** in each terminal.

---

## 6. Changed `backend\.env`? Restart the backend

The backend reads `.env` **only when it starts**. `--reload` restarts it when you change
Python files, but **not** when you change `.env`. After editing keys or settings:

1. Press **Ctrl + C** in the backend terminal.
2. Run `uvicorn app.main:app --reload` again.

---

## 7. Run the tests

Tests use sample data only. They **never** call the real job APIs or use your quota.

```powershell
# Backend (from the project folder)
venv\Scripts\activate
cd backend
pytest -q

# Frontend (from the project folder)
cd frontend
npm test
```

---

## 8. Problems and fixes

| Problem | Fix |
|---|---|
| `uvicorn` / `pytest` is not recognized | The venv is off. Run `venv\Scripts\activate` first; your prompt should start with `(venv)` |
| "Running scripts is disabled" | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then try again |
| Page loads but upload/search says "backend isn't responding" | The backend isn't running. Start Terminal 1 and wait for "startup complete" |
| Only "(Demo)" companies show | No keys in `backend\.env`, or the backend wasn't restarted after adding them (see section 6) |
| Search shows `JSearch: error: HTTP 401/403` | Wrong JSearch key, or you haven't subscribed to the free plan on RapidAPI |
| Search shows `... HTTP 429 - API limit reached` | Free quota used up. Other sources still work; try again later |
| `Address already in use` / port 8000 busy | Another backend is already running. Close that terminal, or stop it with Ctrl + C |
| `npm run dev` fails with missing packages | Run `npm install` in the `frontend` folder |
| `npm install` shows "vulnerabilities" | Safe to ignore for local use. They're in dev tools only, not in the built app |
| Install is very slow or files get locked | The project is inside OneDrive. Pause OneDrive syncing while installing, or move the project to e.g. `C:\Projects` |

---

## 9. macOS / Linux

Same steps, with these differences:

| Windows | macOS / Linux |
|---|---|
| `venv\Scripts\activate` | `source venv/bin/activate` |
| `python -m venv venv` | `python3 -m venv venv` |
| `copy .env.example .env` | `cp .env.example .env` |
| `.bat` shortcuts | not available; use the commands above |

---

## Quick reference

```powershell
# Backend (Terminal 1)
venv\Scripts\activate
cd backend
uvicorn app.main:app --reload        # → http://localhost:8000

# Frontend (Terminal 2)
cd frontend
npm run dev                          # → http://localhost:5173
```
