import { useState } from "react";
import { LEVEL_LABELS, experienceLevel, formatSalary, scoreColor, timeAgo } from "../lib/jobUtils.js";

export default function JobCard({ job, isSaved, onToggleSave, children }) {
  const [open, setOpen] = useState(false);
  const salary = formatSalary(job);
  const posted = timeAgo(job.posted_at);
  const level = experienceLevel(job);
  const desc = job.description || "";

  return (
    <article className="card">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h3 className="text-lg font-semibold text-slate-900">{job.title}</h3>
          <p className="text-sm text-slate-600">
            <span className="font-medium text-slate-800">{job.company}</span> · {job.location}
            {job.is_remote && <span className="chip ml-2 bg-teal-50 text-teal-700">Remote</span>}
          </p>
          <p className="mt-1 flex flex-wrap gap-x-3 text-xs text-slate-500">
            {salary && <span>💰 {salary}</span>}
            {posted && <span>🕒 {posted}</span>}
            {level !== "unknown" && <span>🎯 {LEVEL_LABELS[level]}</span>}
            <span>via {job.source}</span>
          </p>
        </div>
        <div className={`shrink-0 rounded-xl px-3 py-2 text-center ${scoreColor(job.match_score)}`}>
          <div className="text-2xl font-bold leading-none">{job.match_score}%</div>
          <div className="text-[10px] uppercase tracking-wide">match</div>
        </div>
      </div>

      {job.experience_note && (
        <p className="mt-2 inline-block rounded-md bg-amber-50 px-2 py-1 text-xs text-amber-800">
          ⚠ {job.experience_note}
        </p>
      )}

      {(job.matched_skills?.length > 0 || job.missing_skills?.length > 0) && (
        <div className="mt-3 space-y-1.5 text-sm">
          {job.matched_skills?.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-xs text-slate-500">You have:</span>
              {job.matched_skills.map((s) => <span key={s} className="chip bg-emerald-50 text-emerald-700">✓ {s}</span>)}
            </div>
          )}
          {job.missing_skills?.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-xs text-slate-500">Missing:</span>
              {job.missing_skills.map((s) => <span key={s} className="chip bg-rose-50 text-rose-700">{s}</span>)}
            </div>
          )}
        </div>
      )}

      {desc && (
        <p className="mt-3 whitespace-pre-line text-sm text-slate-700">
          {open ? desc : desc.slice(0, 260) + (desc.length > 260 ? "…" : "")}
          {desc.length > 260 && (
            <button className="ml-1 font-medium text-indigo-600 hover:underline" onClick={() => setOpen(!open)}>
              {open ? "Show less" : "Read more"}
            </button>
          )}
        </p>
      )}

      <div className="mt-4 flex flex-wrap items-center gap-2">
        {job.apply?.url && (
          <a className="btn-primary" href={job.apply.url} target="_blank" rel="noopener noreferrer">
            {job.apply.is_company_site ? "Apply on Company Site" : `Apply on ${job.apply.label || "job site"}`} ↗
          </a>
        )}
        <button className="btn-ghost" onClick={() => onToggleSave(job)}>
          {isSaved ? "★ Saved" : "☆ Save"}
        </button>
        {children}
      </div>

      {job.apply?.other_links?.length > 0 && (
        <p className="mt-2 text-xs text-slate-500">
          Also on:{" "}
          {job.apply.other_links.map((l, i) => (
            <span key={l.url}>
              {i > 0 && " · "}
              <a className="text-indigo-600 hover:underline" href={l.url} target="_blank" rel="noopener noreferrer">
                {l.publisher}
              </a>
            </span>
          ))}
        </p>
      )}
    </article>
  );
}
