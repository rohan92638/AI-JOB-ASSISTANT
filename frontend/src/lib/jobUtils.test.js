import { describe, expect, it } from "vitest";
import {
  experienceLevel, filterJobs, formatSalary, internshalaUrl, savedJobsToCsv, sortJobs, timeAgo,
} from "./jobUtils.js";
import { setStatus, toggleSaved } from "./storage.js";

const NOW = Date.parse("2026-12-10T00:00:00Z");
const jobs = [
  { id: "a", title: "Python Developer", location: "Pune", is_remote: false, match_score: 80, experience_months: 24, posted_at: "2026-12-09T00:00:00Z", salary_max: 1400000 },
  { id: "b", title: "Senior Data Scientist", location: "Remote", is_remote: true, match_score: 60, experience_months: null, posted_at: "2026-11-01T00:00:00Z", salary_max: 2500000 },
  { id: "c", title: "Frontend Intern", location: "Noida", is_remote: false, match_score: 40, experience_months: 0, posted_at: null },
];

describe("experienceLevel", () => {
  it("uses title keywords and months", () => {
    expect(experienceLevel(jobs[0])).toBe("mid");
    expect(experienceLevel(jobs[1])).toBe("senior");
    expect(experienceLevel(jobs[2])).toBe("internship");
    expect(experienceLevel({ title: "Developer" })).toBe("unknown");
  });
});

describe("filterJobs", () => {
  it("filters by score, workplace, location, level and date", () => {
    expect(filterJobs(jobs, { minScore: 50 }, NOW).map((j) => j.id)).toEqual(["a", "b"]);
    expect(filterJobs(jobs, { workplace: "remote" }, NOW).map((j) => j.id)).toEqual(["b"]);
    expect(filterJobs(jobs, { location: "noi" }, NOW).map((j) => j.id)).toEqual(["c"]);
    expect(filterJobs(jobs, { level: "senior" }, NOW).map((j) => j.id)).toEqual(["b"]);
    expect(filterJobs(jobs, { postedWithinDays: 7 }, NOW).map((j) => j.id)).toEqual(["a"]);
  });
});

describe("sortJobs", () => {
  it("sorts by match, date and salary", () => {
    expect(sortJobs(jobs, "match").map((j) => j.id)).toEqual(["a", "b", "c"]);
    expect(sortJobs(jobs, "date").map((j) => j.id)).toEqual(["a", "b", "c"]);
    expect(sortJobs(jobs, "salary").map((j) => j.id)).toEqual(["b", "a", "c"]);
  });
});

describe("formatting", () => {
  it("formats INR salaries as LPA", () => {
    expect(formatSalary({ salary_min: 800000, salary_max: 1400000, salary_currency: "INR", salary_period: "YEAR" })).toBe("₹8–14 LPA");
    expect(formatSalary({ salary_min: 650000, salary_max: null, salary_currency: "INR", salary_period: "YEAR" })).toBe("₹6.5 LPA");
    expect(formatSalary({ salary_min: 30000, salary_max: 45000, salary_currency: "INR", salary_period: "MONTH" })).toBe("₹30,000–45,000 / month");
    expect(formatSalary({ salary_min: 120000, salary_max: 150000, salary_currency: "USD", salary_period: "YEAR" })).toBe("$120,000–150,000 / year");
    expect(formatSalary({ salary_min: 50, salary_max: null, salary_currency: null, salary_period: "HOUR" })).toBe("50 / hour");
    expect(formatSalary({ salary_min: 800000, salary_max: null, salary_currency: null, salary_period: null })).toBe("800,000");
    expect(formatSalary({ salary_min: null, salary_max: null })).toBeNull();
  });
  it("shows time ago", () => {
    expect(timeAgo("2026-12-09T00:00:00Z", NOW)).toBe("1 day ago");
    expect(timeAgo(null, NOW)).toBeNull();
  });
  it("builds Internshala links", () => {
    expect(internshalaUrl(["Python"], 0)).toBe("https://internshala.com/internships/python-internship");
    expect(internshalaUrl(["C++"], 3)).toBe("https://internshala.com/jobs/c-plus-plus-jobs");
    expect(internshalaUrl([], 0)).toBe("https://internshala.com/internships");
  });
});

describe("saved jobs", () => {
  it("toggles, sets status and exports CSV", () => {
    let saved = toggleSaved({}, { ...jobs[0], company: 'Acme, "Demo"', apply: { url: "https://x.com" } }, new Date("2026-12-10"));
    expect(saved.a.status).toBe("Saved");
    saved = setStatus(saved, "a", "Applied");
    expect(saved.a.status).toBe("Applied");
    expect(setStatus(saved, "a", "Nope")).toBe(saved);
    const csv = savedJobsToCsv(Object.values(saved));
    expect(csv.split("\n")[1]).toBe('Python Developer,"Acme, ""Demo""",Pune,80,Applied,https://x.com,2026-12-10');
    expect(toggleSaved(saved, jobs[0]).a).toBeUndefined();
  });
});
