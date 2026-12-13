import { useEffect, useMemo, useState } from "react";
import { searchJobs, uploadResume } from "./api.js";
import UploadStep from "./components/UploadStep.jsx";
import ProfileEditor from "./components/ProfileEditor.jsx";
import JobCard from "./components/JobCard.jsx";
import JobFilters from "./components/JobFilters.jsx";
import SavedJobs from "./components/SavedJobs.jsx";
import { DEFAULT_FILTERS, filterJobs, internshalaUrl, sortJobs } from "./lib/jobUtils.js";
import {
  clearAllData, loadSavedJobs, loadSession, saveSession, setStatus, storeSavedJobs, toggleSaved,
} from "./lib/storage.js";

const EMPTY_OPTIONS = { query: "", location: "", remoteOnly: false };

export default function App() {
  const session = useMemo(loadSession, []);
  const [step, setStep] = useState("upload"); // upload | profile | results
  const [view, setView] = useState("results"); // results | saved
  const [profile, setProfile] = useState(session.profile);
  const [resumeText, setResumeText] = useState(session.resumeText);
  const [filename, setFilename] = useState(session.filename);
  const [options, setOptions] = useState(EMPTY_OPTIONS);
  const [result, setResult] = useState(null);
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [sortBy, setSortBy] = useState("match");
  const [saved, setSaved] = useState(loadSavedJobs);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [warnings, setWarnings] = useState([]);

  // Remember profile and saved jobs in this browser
  useEffect(() => { if (profile) saveSession({ profile, resumeText, filename }); }, [profile, resumeText, filename]);
  useEffect(() => { storeSavedJobs(saved); }, [saved]);
  // An old error message shouldn't stay on screen after moving to another page
  useEffect(() => { setError(""); }, [step]);

  async function handleUpload(file) {
    setLoading(true);
    setError("");
    try {
      const data = await uploadResume(file);
      setProfile(data.profile);
      setResumeText(data.resume_text);
      setFilename(data.filename);
      setWarnings(data.warnings || []);
      setOptions(EMPTY_OPTIONS);
      setStep("profile");
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleSearch() {
    setLoading(true);
    setError("");
    setWarnings([]);
    try {
      const data = await searchJobs({ profile, resumeText, ...options });
      setResult(data);
      setFilters(DEFAULT_FILTERS);
      setView("results");
      setStep("results");
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  function handleClear() {
    if (!window.confirm("Delete your profile and saved jobs from this browser?")) return;
    clearAllData();
    setProfile(null); setResumeText(""); setFilename(""); setSaved({}); setResult(null);
    setStep("upload");
  }

  const visibleJobs = useMemo(
    () => (result ? sortJobs(filterJobs(result.jobs, filters), sortBy) : []),
    [result, filters, sortBy]
  );
  const savedCount = Object.keys(saved).length;

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <button className="flex items-center gap-2 font-bold text-slate-900" onClick={() => setStep(profile ? "profile" : "upload")}>
            <img src="/favicon.svg" alt="" className="h-7 w-7" /> AI Job Finder
          </button>
          <nav className="flex items-center gap-2 text-sm">
            {result && (
              <button className={`btn ${step === "results" && view === "results" ? "bg-slate-100" : ""}`}
                onClick={() => { setStep("results"); setView("results"); }}>Results</button>
            )}
            <button className={`btn ${step === "results" && view === "saved" ? "bg-slate-100" : ""}`}
              onClick={() => { setStep("results"); setView("saved"); }}>
              Saved jobs {savedCount > 0 && <span className="chip bg-indigo-600 text-white">{savedCount}</span>}
            </button>
            {(profile || savedCount > 0) && (
              <button className="btn text-slate-500 hover:text-red-600" onClick={handleClear}>Clear my data</button>
            )}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-8">
        {error && (
          <div className="mx-auto mb-6 max-w-3xl rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {step === "upload" && (
          <UploadStep onUpload={handleUpload} loading={loading}
            savedFilename={profile ? filename || "saved profile" : ""} onContinueSaved={() => setStep("profile")} />
        )}

        {step === "profile" && warnings.length > 0 && (
          <div className="mx-auto mb-6 max-w-3xl rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
            {warnings.map((w) => <p key={w}>{w}</p>)}
          </div>
        )}

        {step === "profile" && profile && (
          <ProfileEditor profile={profile} setProfile={setProfile} filename={filename}
            options={options} setOptions={setOptions} onSearch={handleSearch}
            onBack={() => setStep("upload")} loading={loading} />
        )}

        {step === "results" && view === "saved" && (
          <SavedJobs saved={saved} onToggleSave={(job) => setSaved(toggleSaved(saved, job))}
            onStatus={(id, s) => setSaved(setStatus(saved, id, s))} />
        )}

        {step === "results" && view === "results" && !result && (
          <div className="card text-center text-slate-600">No search yet. Upload your resume to start.</div>
        )}

        {step === "results" && view === "results" && result && (
          <div className="space-y-5">
            {result.demo_mode && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
                <b>Demo mode:</b> these are sample jobs from made-up companies. Add your JSearch / Adzuna keys to
                <code className="mx-1 rounded bg-amber-100 px-1">backend/.env</code> to see real openings.
              </div>
            )}

            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <h2 className="text-2xl font-bold text-slate-900">
                  {visibleJobs.length} matching job{visibleJobs.length === 1 ? "" : "s"}
                </h2>
                <p className="text-sm text-slate-600">
                  Searched “{result.query?.what}”
                  {result.query?.remote_only ? " (remote only)" : result.query?.where ? ` in ${result.query.where}` : ""} ·
                  ranked by {result.matcher}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <a className="btn-ghost" href={internshalaUrl(profile?.skills, profile?.experience_years)} target="_blank" rel="noopener noreferrer">
                  Search on Internshala ↗
                </a>
                <button className="btn-ghost" onClick={() => setStep("profile")}>Edit profile</button>
              </div>
            </div>

            {result.query?.fallback_where && (
              <div className="rounded-lg border border-sky-200 bg-sky-50 px-4 py-2 text-sm text-sky-800">
                Only a few jobs were found in {result.query.where}, so we also searched all of {result.query.fallback_where}.
              </div>
            )}

            {Object.values(result.sources || {}).some((s) => s.startsWith("error")) && (
              <div className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-xs text-slate-600">
                Some sources had problems:{" "}
                {Object.entries(result.sources).map(([k, v]) => `${k}: ${v}`).join(" · ")}
              </div>
            )}

            {result.skill_gap?.length > 0 && (
              <div className="card">
                <h3 className="font-semibold">📈 Skills to learn next</h3>
                <p className="mb-2 text-sm text-slate-600">Missing skills that appear most in your top matches:</p>
                <div className="flex flex-wrap gap-2">
                  {result.skill_gap.map((g) => (
                    <span key={g.skill} className="chip bg-violet-50 text-violet-700">
                      {g.skill} <span className="text-violet-400">· {g.jobs} job{g.jobs > 1 ? "s" : ""}</span>
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div className="grid gap-5 lg:grid-cols-[260px_1fr]">
              <div>
                <JobFilters filters={filters} setFilters={setFilters} sortBy={sortBy} setSortBy={setSortBy} />
              </div>
              <div className="space-y-4">
                {visibleJobs.length === 0 && (
                  <div className="card text-center text-slate-600">
                    No jobs match these filters. Try resetting the filters or editing your profile.
                  </div>
                )}
                {visibleJobs.map((job) => (
                  <JobCard key={job.id} job={job} isSaved={!!saved[job.id]}
                    onToggleSave={(j) => setSaved(toggleSaved(saved, j))} />
                ))}
              </div>
            </div>
          </div>
        )}
      </main>

      <footer className="py-6 text-center text-xs text-slate-400">
        Jobs via JSearch (Google for Jobs), Adzuna and company career boards. Always check details on the employer's site.
      </footer>
    </div>
  );
}
