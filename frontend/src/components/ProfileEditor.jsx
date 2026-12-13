import { useState } from "react";

function ChipList({ items, onRemove, color = "bg-indigo-50 text-indigo-700" }) {
  if (!items.length) return <p className="text-sm text-slate-400">None found. Add some below.</p>;
  return (
    <div className="flex flex-wrap gap-2">
      {items.map((item) => (
        <span key={item} className={`chip ${color}`}>
          {item}
          <button aria-label={`Remove ${item}`} className="ml-0.5 text-slate-400 hover:text-red-600" onClick={() => onRemove(item)}>
            ×
          </button>
        </span>
      ))}
    </div>
  );
}

function AddInput({ placeholder, onAdd }) {
  const [value, setValue] = useState("");
  function submit(e) {
    e.preventDefault();
    value.split(",").map((v) => v.trim()).filter(Boolean).forEach(onAdd);
    setValue("");
  }
  return (
    <form onSubmit={submit} className="mt-3 flex gap-2">
      <input className="input" value={value} onChange={(e) => setValue(e.target.value)} placeholder={placeholder} />
      <button className="btn-ghost" type="submit">Add</button>
    </form>
  );
}

export default function ProfileEditor({ profile, setProfile, filename, options, setOptions, onSearch, onBack, loading }) {
  const update = (patch) => setProfile({ ...profile, ...patch });
  const addTo = (field) => (value) => {
    if (!profile[field].some((x) => x.toLowerCase() === value.toLowerCase())) update({ [field]: [...profile[field], value] });
  };
  const removeFrom = (field) => (value) => update({ [field]: profile[field].filter((x) => x !== value) });

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Check your profile</h2>
          <p className="text-sm text-slate-600">
            We read this from <span className="font-medium">{filename || "your resume"}</span>. Fix anything that's wrong, then search.
          </p>
        </div>
        <button className="btn-ghost" onClick={onBack}>Upload another</button>
      </div>

      <div className="card">
        <h3 className="mb-3 font-semibold">Skills ({profile.skills.length})</h3>
        <ChipList items={profile.skills} onRemove={removeFrom("skills")} />
        <AddInput placeholder="Add skills, e.g. React, AWS" onAdd={addTo("skills")} />
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        <div className="card">
          <h3 className="mb-3 font-semibold">Job titles</h3>
          <ChipList items={profile.job_titles} onRemove={removeFrom("job_titles")} color="bg-sky-50 text-sky-700" />
          <AddInput placeholder="e.g. Data Analyst" onAdd={addTo("job_titles")} />
        </div>
        <div className="card space-y-4">
          <label className="block">
            <span className="text-sm font-semibold">Experience (years)</span>
            <input
              type="number" min="0" max="50" step="0.5" className="input mt-1"
              value={profile.experience_years}
              onChange={(e) => update({ experience_years: Math.max(0, Number(e.target.value) || 0) })}
            />
          </label>
          <label className="block">
            <span className="text-sm font-semibold">Your location</span>
            <input className="input mt-1" value={profile.location || ""} placeholder="e.g. Bangalore"
              onChange={(e) => update({ location: e.target.value })} />
          </label>
          <div>
            <span className="text-sm font-semibold">Education</span>
            <p className="mt-1 text-sm text-slate-600">{profile.education.join(", ") || "Not found"}</p>
          </div>
        </div>
      </div>

      <div className="card">
        <h3 className="mb-3 font-semibold">Search options</h3>
        <div className="grid gap-4 md:grid-cols-3">
          <label className="block md:col-span-2">
            <span className="text-sm text-slate-600">Job title to search (optional)</span>
            <input className="input mt-1" value={options.query} placeholder={profile.job_titles[0] || "Uses your top job title"}
              onChange={(e) => setOptions({ ...options, query: e.target.value })} />
          </label>
          <label className="block">
            <span className="text-sm text-slate-600">Search location (optional)</span>
            <input className="input mt-1" value={options.location} placeholder={profile.location || "Anywhere in India"}
              onChange={(e) => setOptions({ ...options, location: e.target.value })} />
          </label>
        </div>
        <label className="mt-4 flex items-center gap-2 text-sm">
          <input type="checkbox" checked={options.remoteOnly} onChange={(e) => setOptions({ ...options, remoteOnly: e.target.checked })} />
          Remote jobs only
        </label>
      </div>

      <div className="flex justify-end">
        <button className="btn-primary px-6 py-3 text-base" disabled={loading} onClick={onSearch}>
          {loading ? "Searching jobs… (up to 10 seconds)" : "Find matching jobs →"}
        </button>
      </div>
    </div>
  );
}
