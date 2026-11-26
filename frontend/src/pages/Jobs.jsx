import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { ErrorBox, JobMeta, PageTitle, ScamBanner, SkillChips, Spinner } from "../components/ui";

export default function Jobs() {
  const [filters, setFilters] = useState({ q: "", location: "", job_type: "", hide_scams: false });
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  function load(p = 1) {
    setError("");
    setData(null);
    setPage(p);
    const params = { page: p, size: 12, hide_scams: filters.hide_scams };
    if (filters.q) params.q = filters.q;
    if (filters.location) params.location = filters.location;
    if (filters.job_type) params.job_type = filters.job_type;
    api.searchJobs(params).then(setData).catch((e) => setError(e.message));
  }

  useEffect(() => { load(1); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const set = (k) => (e) => setFilters({ ...filters, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const pages = data ? Math.max(1, Math.ceil(data.total / 12)) : 1;

  return (
    <div>
      <PageTitle title="Browse jobs" subtitle={data ? `${data.total} jobs found` : " "} />
      <form onSubmit={(e) => { e.preventDefault(); load(1); }} className="card mb-6 grid gap-3 p-4 md:grid-cols-[2fr_1fr_1fr_auto]">
        <input className="input" placeholder="Title, skill or company" value={filters.q} onChange={set("q")} />
        <input className="input" placeholder="City" value={filters.location} onChange={set("location")} />
        <select className="input" value={filters.job_type} onChange={set("job_type")}>
          <option value="">All types</option>
          <option value="full-time">Full-time</option>
          <option value="internship">Internship</option>
        </select>
        <button className="btn-primary">Search</button>
        <label className="flex items-center gap-2 text-sm text-muted md:col-span-4">
          <input type="checkbox" checked={filters.hide_scams} onChange={set("hide_scams")} /> Hide suspicious postings
        </label>
      </form>

      <ErrorBox message={error} />
      {!data && !error && <Spinner />}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {data?.items.map((job) => (
          <Link key={job.id} to={`/jobs/${job.id}`} className="card block p-5 transition hover:border-brand">
            <h3 className="font-bold">{job.title}</h3>
            <div className="mt-1"><JobMeta job={job} /></div>
            <div className="mt-3"><SkillChips skills={job.skills} max={5} /></div>
            {job.scam_score >= 0.3 && <div className="mt-3"><ScamBanner score={job.scam_score} compact /></div>}
          </Link>
        ))}
      </div>
      {data && pages > 1 && (
        <div className="mt-6 flex items-center justify-center gap-3">
          <button className="btn-ghost" disabled={page <= 1} onClick={() => load(page - 1)}>← Prev</button>
          <span className="text-sm text-muted">Page {page} of {pages}</span>
          <button className="btn-ghost" disabled={page >= pages} onClick={() => load(page + 1)}>Next →</button>
        </div>
      )}
    </div>
  );
}
