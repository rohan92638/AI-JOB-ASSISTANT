# Progress

## Status: running on the user's PC. Review bugs 1-12 fixed (Dec 13, 2026).

| Phase | Status |
|---|---|
| 1 Setup | ✅ Done, running on PC |
| 2 Resume parsing | ✅ Done (two-column PDFs supported) |
| 3 Upload + editable profile | ✅ Done |
| 4 Job fetching (JSearch, Adzuna, boards, dedupe, cache) | ✅ Done, tested with mocks |
| 5 Matching (MiniLM + skills + experience) | ✅ Done, needs calibration with real jobs |
| 6 Results UI | ✅ Done |
| 7 Testing + polish | ✅ 51 backend tests + frontend helper tests |
| 8 Deploy files | ✅ Written, not deployed |
| 9 Extras (saved jobs, tracker, CSV, skill gap) | ✅ Done |

## Fixed in review round 1
1. Match % range now configurable (MATCH_SIM_LOW/HIGH) + `scripts/calibrate.py` to measure it
2. Experience factor in the score + "Needs 5+ yrs (you have 2)" note on cards
3. Search uses the latest job title (first in Experience section)
4. User-added skills not in skills.json are matched in job descriptions
5. Small city with < 10 jobs -> also searches all India (banner in UI)
6. Remote-only uses JSearch `remote_jobs_only`
7. More results: JSearch 2 pages, Adzuna 50 per page
8. Ambiguous skills (Excel, Swift, Oracle, ML, Spark, SAP...) need exact case
9. Two-column PDF resumes read column by column
10. Location only from contact area or "Location:/Address:" line
11. Salary display handles currency and period (LPA only for INR/year)
12. "Sr."/"Senior", "(Remote)", "- Pune", "II" title variants merged as duplicates

## Fixed in round 2 (real APIs)
- JSearch moved to `/search-v2` (old `/search` = 404). v2 returns 0 jobs for num_pages > 1,
  so pages are fetched one by one with `cursor`. Remote filter is now `work_from_home`
  (replaces item 6 above). "Anywhere" location = remote. Currency guessed from country.
- Adzuna: hide predicted salaries, currency from ADZUNA_COUNTRY, max_days_old=30,
  "all India" retry skips a source that already failed (saves free calls).
- Security: failed requests no longer log the URL (Adzuna's URL contains app_id/app_key).
- set_api_keys.py: key test is optional (Adzuna free plan = 25 calls), JSearch test uses v2.
- JSearch tested with a real key: real jobs, demo_mode false. Adzuna tested with mocks only.

## Still to do
### Needs the user (on the PC)
- [x] Add real JSearch + Adzuna keys, run real searches (Dec 13: both return real jobs)
- [ ] Run `python scripts/calibrate.py <resume>` and set MATCH_SIM_LOW/HIGH
- [ ] Click "Search on Internshala" once to confirm the link works
- [x] `npm test` and `npm run build` (7 tests pass, build OK)

### Security / maintenance
- [ ] Upgrade Vite 5 -> 6+ and Vitest 2 -> 3+ (npm audit warnings), retest
- [ ] Rate limiter: clean up old IPs; note it is per-process (not shared across workers)
- [ ] Uploads > 1 MB are briefly spooled to a temp file by FastAPI: fix or reword the privacy note
- [ ] One requests.Session per thread
- [ ] Don't cache empty search results for the full 6 hours
- [ ] Support JSearch via OpenWeb Ninja (different URL + header) as well as RapidAPI

### Features / quality
- [ ] Component + end-to-end browser tests
- [ ] "Load more" / pagination
- [ ] OCR for scanned PDFs
- [ ] Mobile layout + accessibility review
- [ ] Git repo + first commit
- [ ] Deploy (Render free 512 MB is tight for PyTorch: consider ONNX MiniLM)

## Known limitations
- Skill detection only knows skills in skills.json (plus the user's own added skills).
- Experience from date ranges is a best guess; the user can edit it.
- Internshala link is a search page, not specific jobs (no public API).
