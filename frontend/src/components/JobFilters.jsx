import { DEFAULT_FILTERS, LEVEL_LABELS } from "../lib/jobUtils.js";

export default function JobFilters({ filters, setFilters, sortBy, setSortBy }) {
  const set = (patch) => setFilters({ ...filters, ...patch });
  return (
    <aside className="card space-y-4 text-sm lg:sticky lg:top-4">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold">Filters</h3>
        <button className="text-xs text-indigo-600 hover:underline" onClick={() => setFilters(DEFAULT_FILTERS)}>
          Reset
        </button>
      </div>

      <label className="block">
        <span className="text-slate-600">Sort by</span>
        <select className="input mt-1" value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
          <option value="match">Best match</option>
          <option value="date">Newest</option>
          <option value="salary">Highest salary</option>
        </select>
      </label>

      <label className="block">
        <span className="text-slate-600">Minimum match: {filters.minScore}%</span>
        <input type="range" min="0" max="90" step="5" className="mt-1 w-full accent-indigo-600"
          value={filters.minScore} onChange={(e) => set({ minScore: Number(e.target.value) })} />
      </label>

      <label className="block">
        <span className="text-slate-600">Location contains</span>
        <input className="input mt-1" placeholder="e.g. Pune" value={filters.location}
          onChange={(e) => set({ location: e.target.value })} />
      </label>

      <label className="block">
        <span className="text-slate-600">Workplace</span>
        <select className="input mt-1" value={filters.workplace} onChange={(e) => set({ workplace: e.target.value })}>
          <option value="any">Any</option>
          <option value="remote">Remote</option>
          <option value="onsite">On-site / hybrid</option>
        </select>
      </label>

      <label className="block">
        <span className="text-slate-600">Experience level</span>
        <select className="input mt-1" value={filters.level} onChange={(e) => set({ level: e.target.value })}>
          <option value="any">Any</option>
          {Object.entries(LEVEL_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </label>

      <label className="block">
        <span className="text-slate-600">Posted</span>
        <select className="input mt-1" value={filters.postedWithinDays}
          onChange={(e) => set({ postedWithinDays: Number(e.target.value) })}>
          <option value={0}>Any time</option>
          <option value={1}>Last 24 hours</option>
          <option value={3}>Last 3 days</option>
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
        </select>
      </label>
    </aside>
  );
}
