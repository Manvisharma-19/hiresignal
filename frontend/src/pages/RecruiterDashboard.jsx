import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { ErrorBox, JobMeta, PageTitle, ScamBanner, SkillChips } from "../components/ui";

const EMPTY = {
  title: "", company: "", location: "", remote: false, job_type: "full-time", description: "",
  skills: "", min_experience: 0, salary_min: "", salary_max: "", contact_email: "", apply_url: "",
};

function toPayload(f) {
  return {
    ...f,
    skills: f.skills.split(",").map((s) => s.trim()).filter(Boolean),
    min_experience: Number(f.min_experience) || 0,
    salary_min: f.salary_min === "" ? null : Number(f.salary_min),
    salary_max: f.salary_max === "" ? null : Number(f.salary_max),
  };
}

export default function RecruiterDashboard() {
  const [jobs, setJobs] = useState([]);
  const [form, setForm] = useState(EMPTY);
  const [check, setCheck] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const loadJobs = () => api.myJobs().then(setJobs).catch((e) => setError(e.message));
  useEffect(() => { loadJobs(); }, []);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  async function runCheck() {
    setError("");
    try { setCheck(await api.checkJob(toPayload(form))); } catch (e) { setError(e.message); }
  }

  async function publish(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.createJob(toPayload(form));
      setForm(EMPTY);
      setCheck(null);
      loadJobs();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function remove(id) {
    await api.deleteJob(id).catch((e) => setError(e.message));
    loadJobs();
  }

  return (
    <div>
      <PageTitle title="Recruiter dashboard" subtitle="Post jobs, check their quality, and see ranked candidates." />
      <div className="grid gap-6 lg:grid-cols-[3fr_2fr]">
        <form onSubmit={publish} className="card space-y-4 p-6">
          <h2 className="text-xl font-bold">Post a job</h2>
          <div className="grid gap-4 md:grid-cols-2">
            <div><label className="label">Job title</label><input className="input" value={form.title} onChange={set("title")} required /></div>
            <div><label className="label">Company</label><input className="input" value={form.company} onChange={set("company")} required /></div>
            <div><label className="label">City</label><input className="input" value={form.location} onChange={set("location")} /></div>
            <div>
              <label className="label">Type</label>
              <select className="input" value={form.job_type} onChange={set("job_type")}>
                <option value="full-time">Full-time</option><option value="internship">Internship</option>
              </select>
            </div>
            <div><label className="label">Min experience (years)</label><input type="number" min="0" step="0.5" className="input" value={form.min_experience} onChange={set("min_experience")} /></div>
            <div className="grid grid-cols-2 gap-2">
              <div><label className="label">Salary min (LPA)</label><input type="number" min="0" step="0.1" className="input" value={form.salary_min} onChange={set("salary_min")} /></div>
              <div><label className="label">Salary max (LPA)</label><input type="number" min="0" step="0.1" className="input" value={form.salary_max} onChange={set("salary_max")} /></div>
            </div>
          </div>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.remote} onChange={set("remote")} /> Remote job</label>
          <div><label className="label">Required skills (comma separated)</label><input className="input" placeholder="Python, FastAPI, PostgreSQL" value={form.skills} onChange={set("skills")} /></div>
          <div><label className="label">Description</label><textarea rows={8} className="input" value={form.description} onChange={set("description")} required minLength={20} /></div>
          <div className="grid gap-4 md:grid-cols-2">
            <div><label className="label">Contact email</label><input type="email" className="input" value={form.contact_email} onChange={set("contact_email")} /></div>
            <div><label className="label">Apply URL</label><input type="url" className="input" value={form.apply_url} onChange={set("apply_url")} /></div>
          </div>
          <ErrorBox message={error} />
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn-ghost" onClick={runCheck}>Check quality</button>
            <button className="btn-primary" disabled={busy}>{busy ? "Publishing..." : "Publish job"}</button>
          </div>
        </form>

        <div className="space-y-6">
          {check && (
            <div className="card p-6">
              <div className="flex items-center justify-between">
                <h3 className="text-lg font-bold">Description quality</h3>
                <span className={`text-3xl font-bold ${check.score >= 75 ? "text-good" : check.score >= 50 ? "text-warn" : "text-bad"}`}>{check.score}</span>
              </div>
              {check.suggestions.length ? (
                <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted">{check.suggestions.map((s) => <li key={s}>{s}</li>)}</ul>
              ) : <p className="mt-2 text-sm text-good">Looks great!</p>}
              <p className="mt-4 text-sm font-semibold">Skills we detected</p>
              <div className="mt-2"><SkillChips skills={check.detected_skills} /></div>
              {check.scam_score >= 0.3 && <div className="mt-4"><ScamBanner score={check.scam_score} reasons={check.scam_reasons} /></div>}
            </div>
          )}
          <div className="card p-6">
            <h3 className="text-lg font-bold">Your jobs ({jobs.length})</h3>
            {!jobs.length && <p className="mt-2 text-sm text-muted">Nothing posted yet.</p>}
            <ul className="mt-3 divide-y divide-line">
              {jobs.map((j) => (
                <li key={j.id} className="py-3">
                  <Link to={`/recruiter/jobs/${j.id}`} className="font-semibold hover:text-brand">{j.title}</Link>
                  <JobMeta job={j} />
                  <div className="mt-2 flex gap-2">
                    <Link to={`/recruiter/jobs/${j.id}`} className="btn-ghost !py-1.5">View candidates</Link>
                    <button className="btn !py-1.5 text-muted hover:text-bad" onClick={() => remove(j.id)}>Close job</button>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
