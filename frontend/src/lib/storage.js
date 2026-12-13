// Saves data in the browser (localStorage) so nothing needs a login.
// Wrapped in try/catch: private browsing or full storage must not crash the app.

const KEYS = {
  profile: "jobfinder.profile",
  resumeText: "jobfinder.resumeText",
  filename: "jobfinder.filename",
  saved: "jobfinder.savedJobs",
};

export const STATUSES = ["Saved", "Applied", "Interview", "Rejected", "Offer"];

function read(key, fallback) {
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

function write(key, value) {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* storage unavailable or full: app still works, just doesn't remember */
  }
}

export const loadSession = () => ({
  profile: read(KEYS.profile, null),
  resumeText: read(KEYS.resumeText, ""),
  filename: read(KEYS.filename, ""),
});

export function saveSession({ profile, resumeText, filename }) {
  write(KEYS.profile, profile);
  write(KEYS.resumeText, resumeText);
  write(KEYS.filename, filename);
}

// Saved jobs: { [jobId]: { job, status, savedAt } }
export const loadSavedJobs = () => read(KEYS.saved, {});
export const storeSavedJobs = (saved) => write(KEYS.saved, saved);

export function toggleSaved(saved, job, now = new Date()) {
  const next = { ...saved };
  if (next[job.id]) delete next[job.id];
  else next[job.id] = { job, status: "Saved", savedAt: now.toISOString() };
  return next;
}

export function setStatus(saved, jobId, status) {
  if (!saved[jobId] || !STATUSES.includes(status)) return saved;
  return { ...saved, [jobId]: { ...saved[jobId], status } };
}

export function clearAllData() {
  try {
    Object.values(KEYS).forEach((k) => window.localStorage.removeItem(k));
  } catch {
    /* ignore */
  }
}
