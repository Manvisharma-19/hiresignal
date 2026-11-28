import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { Empty, ErrorBox, JobMeta, MatchRing, PageTitle, ScamBanner, SkillChips, Spinner } from "../components/ui";

function RecCard({ rec, onHide, onSave, saved }) {
  const { job, explanation: e } = rec;
  const [open, setOpen] = useState(false);
  const [aiText, setAiText] = useState("");

  async function toggle() {
    setOpen(!open);
    if (!open && !aiText) {
      api.feedback(job.id, "view").catch(() => {});
      api.explain(job.id).then((r) => setAiText(r.text)).catch(() => {});
    }
  }

  return (
    <article className="card p-5">
      <div className="flex items-start gap-4">
        <MatchRing percent={e.match_percent} />
        <div className="min-w-0 flex-1">
          <Link to={`/jobs/${job.id}`} className="text-lg font-bold hover:text-brand">{job.title}</Link>
          <JobMeta job={job} />
          <div className="mt-3 space-y-2">
            <SkillChips skills={e.matched_skills} tone="good" max={6} />
            <SkillChips skills={e.missing_skills} tone="bad" max={4} />
          </div>
        </div>
      </div>
      {job.scam_score >= 0.3 && <div className="mt-3"><ScamBanner score={job.scam_score} reasons={job.scam_reasons} /></div>}

      {open && (
        <div className="mt-4 rounded-xl bg-paper p-4 text-sm">
          <p className="font-semibold">Why this ranked here</p>
          <ul className="mt-1 space-y-0.5 text-muted">{e.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
          <p className="mt-3">{aiText || "Writing a summary..."}</p>
        </div>
      )}

      <div className="mt-4 flex flex-wrap gap-2">
        <button className="btn-ghost !py-1.5" onClick={toggle}>{open ? "Hide details" : "Why this match?"}</button>
        <button className="btn-ghost !py-1.5" onClick={() => onSave(job.id)} disabled={saved}>{saved ? "Saved ✓" : "Save"}</button>
        <Link to={`/copilot?job=${job.id}`} className="btn-ghost !py-1.5">💬 Ask Copilot</Link>
        <Link to={`/interview/${job.id}`} className="btn-ghost !py-1.5">🎤 Interview prep</Link>
        <button className="btn !py-1.5 text-muted hover:text-bad" onClick={() => onHide(job.id)}>Not interested</button>
      </div>
    </article>
  );
}

export default function Recommendations() {
  const [recs, setRecs] = useState(null);
  const [error, setError] = useState("");
  const [hideScams, setHideScams] = useState(false);
  const [saved, setSaved] = useState(new Set());

  useEffect(() => {
    setRecs(null);
    setError("");
    api.recommendations(hideScams).then(setRecs).catch((e) => setError(e.message));
  }, [hideScams]);

  const hide = (id) => {
    api.feedback(id, "not_interested").catch(() => {});
    setRecs((r) => r.filter((x) => x.job.id !== id));
  };
  const save = (id) => {
    api.feedback(id, "save").catch(() => {});
    setSaved((s) => new Set(s).add(id));
  };

  if (error.includes("Upload your resume"))
    return <Empty title="Let's get you matched" action={{ to: "/profile", label: "Upload resume" }}>Upload your resume or add your skills first.</Empty>;

  return (
    <div>
      <PageTitle title="Jobs for you" subtitle="Ranked by our ML model, with the reasons shown."
        right={
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={hideScams} onChange={(e) => setHideScams(e.target.checked)} />
            Hide suspicious postings
          </label>
        } />
      <ErrorBox message={error} />
      {!recs && !error && <Spinner label="Ranking jobs for you..." />}
      {recs && !recs.length && <Empty title="No matches yet">Try adding more skills to your profile.</Empty>}
      <div className="grid items-start gap-4 md:grid-cols-2">
        {recs?.map((r) => <RecCard key={r.job.id} rec={r} onHide={hide} onSave={save} saved={saved.has(r.job.id)} />)}
      </div>
    </div>
  );
}
