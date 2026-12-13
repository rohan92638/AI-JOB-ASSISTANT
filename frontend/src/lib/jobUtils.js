// Pure helper functions (no React) so they are easy to test.

export function experienceLevel(job) {
  const title = (job.title || "").toLowerCase();
  if (/\b(intern|internship|trainee|apprentice)\b/.test(title) || job.employment_type === "INTERN") return "internship";
  if (/\b(senior|sr\.?|lead|principal|staff|manager|head|architect)\b/.test(title)) return "senior";
  const m = job.experience_months;
  if (m === null || m === undefined) {
    if (/\b(junior|jr\.?|fresher|graduate|entry)\b/.test(title)) return "entry";
    return "unknown";
  }
  if (m < 24) return "entry";
  if (m < 60) return "mid";
  return "senior";
}

export const LEVEL_LABELS = {
  internship: "Internship",
  entry: "Entry (0–2 yrs)",
  mid: "Mid (2–5 yrs)",
  senior: "Senior (5+ yrs)",
  unknown: "Not specified",
};

export const DEFAULT_FILTERS = {
  minScore: 0,
  location: "",
  workplace: "any", // any | remote | onsite
  level: "any",
  postedWithinDays: 0, // 0 = any time
};

export function filterJobs(jobs, filters, now = Date.now()) {
  const f = { ...DEFAULT_FILTERS, ...filters };
  const loc = f.location.trim().toLowerCase();
  return jobs.filter((job) => {
    if ((job.match_score ?? 0) < f.minScore) return false;
    if (loc && !(job.location || "").toLowerCase().includes(loc)) return false;
    if (f.workplace === "remote" && !job.is_remote) return false;
    if (f.workplace === "onsite" && job.is_remote) return false;
    if (f.level !== "any" && experienceLevel(job) !== f.level) return false;
    if (f.postedWithinDays > 0) {
      if (!job.posted_at) return false;
      const ageDays = (now - new Date(job.posted_at).getTime()) / 86400000;
      if (ageDays > f.postedWithinDays) return false;
    }
    return true;
  });
}

export function sortJobs(jobs, by = "match") {
  const copy = [...jobs];
  if (by === "date") {
    copy.sort((a, b) => (Date.parse(b.posted_at) || 0) - (Date.parse(a.posted_at) || 0));
  } else if (by === "salary") {
    copy.sort((a, b) => (b.salary_max ?? b.salary_min ?? -1) - (a.salary_max ?? a.salary_min ?? -1));
  } else {
    copy.sort((a, b) => (b.match_score ?? 0) - (a.match_score ?? 0));
  }
  return copy;
}

const CURRENCY_SYMBOLS = { INR: "₹", USD: "$", EUR: "€", GBP: "£" };
const PERIOD_WORDS = { YEAR: "year", MONTH: "month", WEEK: "week", DAY: "day", HOUR: "hour" };

export function formatSalary(job) {
  const { salary_min: min, salary_max: max, salary_currency: cur, salary_period: period } = job;
  if (min == null && max == null) return null;
  const both = min != null && max != null && min !== max;

  // Indian yearly salary -> "₹8–14 LPA" (lakh per annum)
  if (cur === "INR" && period === "YEAR") {
    const lpa = (v) => `${+(v / 100000).toFixed(1)}`;
    return both ? `₹${lpa(min)}–${lpa(max)} LPA` : `₹${lpa(min ?? max)} LPA`;
  }
  const locale = cur === "INR" ? "en-IN" : "en-US";
  const fmt = (v) => Math.round(v).toLocaleString(locale);
  const amount = both ? `${fmt(min)}–${fmt(max)}` : fmt(min ?? max);
  const symbol = CURRENCY_SYMBOLS[cur];
  const money = symbol ? `${symbol}${amount}` : cur ? `${cur} ${amount}` : amount;
  return PERIOD_WORDS[period] ? `${money} / ${PERIOD_WORDS[period]}` : money;
}

export function timeAgo(iso, now = Date.now()) {
  const t = Date.parse(iso);
  if (!t) return null;
  const days = Math.floor((now - t) / 86400000);
  if (days <= 0) return "Today";
  if (days === 1) return "1 day ago";
  if (days < 30) return `${days} days ago`;
  const months = Math.floor(days / 30);
  return months === 1 ? "1 month ago" : `${months} months ago`;
}

function slug(text) {
  return (text || "")
    .toLowerCase()
    .replace(/\+/g, "-plus")
    .replace(/#/g, "-sharp")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

// "Search on Internshala" link built from the user's top skill
export function internshalaUrl(skills, experienceYears = 0) {
  const top = slug((skills || [])[0] || "");
  if (experienceYears >= 1) {
    return top ? `https://internshala.com/jobs/${top}-jobs` : "https://internshala.com/jobs";
  }
  return top ? `https://internshala.com/internships/${top}-internship` : "https://internshala.com/internships";
}

export function scoreColor(score) {
  if (score >= 75) return "bg-emerald-100 text-emerald-800";
  if (score >= 50) return "bg-amber-100 text-amber-800";
  return "bg-slate-100 text-slate-700";
}

function csvCell(value) {
  const s = value == null ? "" : String(value);
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

export function savedJobsToCsv(savedList) {
  const header = ["Title", "Company", "Location", "Match %", "Status", "Apply link", "Saved on"];
  const rows = savedList.map(({ job, status, savedAt }) => [
    job.title, job.company, job.location, job.match_score, status, job.apply?.url, (savedAt || "").slice(0, 10),
  ]);
  return [header, ...rows].map((r) => r.map(csvCell).join(",")).join("\n");
}
