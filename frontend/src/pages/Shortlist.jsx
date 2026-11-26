import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { Empty, ErrorBox, MatchRing, PageTitle, SkillChips, Spinner } from "../components/ui";

export default function Shortlist() {
  const { id } = useParams();
  const [job, setJob] = useState(null);
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.getJob(id).then(setJob).catch(() => {});
    api.shortlist(id).then(setRows).catch((e) => setError(e.message));
  }, [id]);

  return (
    <div>
      <Link to="/recruiter" className="text-sm text-muted hover:text-ink">← Dashboard</Link>
      <PageTitle title={job ? `Candidates for ${job.title}` : "Candidates"} subtitle="Ranked by the same model that recommends jobs to candidates." />
      <ErrorBox message={error} />
      {!rows && !error && <Spinner />}
      {rows && !rows.length && <Empty title="No candidates yet">Candidates appear here once they upload a resume.</Empty>}
      <div className="space-y-3">
        {rows?.map((c, i) => (
          <div key={c.candidate_email} className="card flex flex-wrap items-start gap-4 p-5">
            <span className="w-6 pt-5 text-sm font-bold text-muted">#{i + 1}</span>
            <MatchRing percent={c.explanation.match_percent} />
            <div className="min-w-0 flex-1">
              <h3 className="text-lg font-bold">{c.candidate_name}</h3>
              <p className="text-sm text-muted">
                {c.candidate_email} · {c.years_experience ? `${c.years_experience} yrs` : "Fresher"} · {c.location || "Location not given"}
              </p>
              <div className="mt-3 space-y-2">
                <SkillChips skills={c.explanation.matched_skills} tone="good" />
                <SkillChips skills={c.explanation.missing_skills} tone="bad" />
              </div>
              <ul className="mt-2 text-sm text-muted">{c.explanation.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
