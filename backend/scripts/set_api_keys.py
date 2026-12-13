"""
Safely save your JSearch and Adzuna API keys into backend/.env and test them.

- Keys are typed with hidden input (nothing shows on screen) and are never printed.
- Only the three key lines in .env are changed; everything else stays as it is.
- Testing is optional (you are asked). A test uses ONE request of each free quota
  (Adzuna's free plan has only 25 test calls in total).

Run:  double-click set-api-keys.bat   (or: python scripts\\set_api_keys.py from backend)
"""
import getpass
import re
import sys
from pathlib import Path

import requests

BACKEND = Path(__file__).resolve().parent.parent
ENV = BACKEND / ".env"
EXAMPLE = BACKEND / ".env.example"


def ask(label: str, current: str) -> str:
    has = bool(current) and not current.lower().startswith("your_")
    hint = " (press Enter to keep the saved one)" if has else ""
    value = getpass.getpass(f"{label}{hint}: ").strip().strip('"').strip("'")
    return value or (current if has else "")


def read_env() -> str:
    if ENV.exists():
        return ENV.read_text(encoding="utf-8")
    return EXAMPLE.read_text(encoding="utf-8")


def get(text: str, name: str) -> str:
    m = re.search(rf"^{name}=(.*)$", text, re.MULTILINE)
    return m.group(1).strip() if m else ""


def put(text: str, name: str, value: str) -> str:
    line = f"{name}={value}"
    if re.search(rf"^{name}=.*$", text, re.MULTILINE):
        return re.sub(rf"^{name}=.*$", lambda _: line, text, flags=re.MULTILINE)
    return text.rstrip("\n") + "\n" + line + "\n"


def test_jsearch(key: str, host: str) -> str:
    try:
        r = requests.get(
            f"https://{host}/search-v2",  # the old /search endpoint was retired (404)
            params={"query": "python developer in india", "num_pages": "1", "country": "in"},
            headers={"X-RapidAPI-Key": key, "X-RapidAPI-Host": host},
            timeout=20,
        )
    except requests.RequestException as exc:
        return f"could not connect ({type(exc).__name__})"
    if r.status_code == 200:
        body = r.json().get("data") or {}
        jobs = body.get("jobs") if isinstance(body, dict) else body
        return f"OK - {len(jobs or [])} jobs returned"
    if r.status_code in (401, 403):
        return f"REJECTED (HTTP {r.status_code}) - wrong key, or you haven't subscribed to the free plan yet"
    if r.status_code == 429:
        return "LIMIT REACHED (HTTP 429) - free quota used up for now"
    return f"unexpected answer (HTTP {r.status_code})"


def test_adzuna(app_id: str, app_key: str, country: str) -> str:
    try:
        r = requests.get(
            f"https://api.adzuna.com/v1/api/jobs/{country}/search/1",
            params={"app_id": app_id, "app_key": app_key, "results_per_page": 5, "what": "python developer"},
            timeout=20,
        )
    except requests.RequestException as exc:
        return f"could not connect ({type(exc).__name__})"
    if r.status_code == 200:
        return f"OK - {r.json().get('count', 0)} matching jobs in Adzuna"
    if r.status_code in (401, 403):
        return f"REJECTED (HTTP {r.status_code}) - check the Application ID and Key"
    if r.status_code == 429:
        return "LIMIT REACHED (HTTP 429)"
    return f"unexpected answer (HTTP {r.status_code})"


def main():
    text = read_env()
    print("\nPaste each key and press Enter. Typing is hidden, that's normal.")
    print("Right-click usually pastes in this window. Leave empty to skip a source.\n")

    jsearch = ask("JSearch  X-RapidAPI-Key", get(text, "JSEARCH_API_KEY"))
    adz_id = ask("Adzuna   Application ID", get(text, "ADZUNA_APP_ID"))
    adz_key = ask("Adzuna   Application Key", get(text, "ADZUNA_APP_KEY"))

    for name, value in (("JSEARCH_API_KEY", jsearch), ("ADZUNA_APP_ID", adz_id), ("ADZUNA_APP_KEY", adz_key)):
        if value and not re.fullmatch(r"[A-Za-z0-9_\-]+", value):
            print(f"\n{name} contains unexpected characters (spaces or symbols). Nothing was saved. Try again.")
            sys.exit(1)

    text = put(text, "JSEARCH_API_KEY", jsearch)
    text = put(text, "ADZUNA_APP_ID", adz_id)
    text = put(text, "ADZUNA_APP_KEY", adz_key)
    ENV.write_text(text, encoding="utf-8")
    print(f"\nSaved to {ENV}  (keys not shown)\n")

    answer = input("Test the keys now? Uses 1 JSearch call + 1 of Adzuna's 25 free calls. [y/N]: ")
    if answer.strip().lower() in ("y", "yes"):
        print("Testing...")
        host = get(text, "JSEARCH_HOST") or "jsearch.p.rapidapi.com"
        country = get(text, "ADZUNA_COUNTRY") or "in"
        print("  JSearch:", test_jsearch(jsearch, host) if jsearch else "skipped (no key)")
        print("  Adzuna: ", test_adzuna(adz_id, adz_key, country) if adz_id and adz_key else "skipped (no keys)")
    else:
        print("Skipped testing (no API calls used).")
    print("\nDone. Go back to Claude and say 'done' (do NOT paste your keys in the chat).")


if __name__ == "__main__":
    main()
