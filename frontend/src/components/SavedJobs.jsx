import JobCard from "./JobCard.jsx";
import { STATUSES } from "../lib/storage.js";
import { savedJobsToCsv } from "../lib/jobUtils.js";

const STATUS_COLORS = {
  Saved: "bg-slate-100 text-slate-700",
  Applied: "bg-sky-100 text-sky-800",
  Interview: "bg-amber-100 text-amber-800",
  Rejected: "bg-rose-100 text-rose-800",
  Offer: "bg-emerald-100 text-emerald-800",
};

export default function SavedJobs({ saved, onToggleSave, onStatus }) {
  const list = Object.values(saved).sort((a, b) => (b.savedAt || "").localeCompare(a.savedAt || ""));
  const counts = STATUSES.map((s) => [s, list.filter((x) => x.status === s).length]);

  function exportCsv() {
    const blob = new Blob(["﻿" + savedJobsToCsv(list)], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "saved-jobs.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  if (!list.length) {
    return (
      <div className="card text-center text-slate-600">
        No saved jobs yet. Click <b>☆ Save</b> on any job to track it here.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {counts.map(([s, n]) => <span key={s} className={`chip ${STATUS_COLORS[s]}`}>{s}: {n}</span>)}
        </div>
        <button className="btn-ghost" onClick={exportCsv}>⬇ Export CSV</button>
      </div>
      {list.map(({ job, status }) => (
        <JobCard key={job.id} job={job} isSaved onToggleSave={onToggleSave}>
          <label className="ml-auto flex items-center gap-2 text-sm">
            Status
            <select className={`rounded-lg border-0 px-2 py-1 text-sm font-medium ${STATUS_COLORS[status]}`}
              value={status} onChange={(e) => onStatus(job.id, e.target.value)}>
              {STATUSES.map((s) => <option key={s}>{s}</option>)}
            </select>
          </label>
        </JobCard>
      ))}
    </div>
  );
}
