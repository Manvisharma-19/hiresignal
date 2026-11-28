import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { ErrorBox, JobMeta, MatchRing, ScamBanner, SkillChips, Spinner } from "../components/ui";

export default function JobDetail() {
  const { id } = useParams();
  const { session } = useAuth();
  const [job, setJob] = useState(null);
  const [match, setMatch] = useState(null);
  const [error, setError] = useState("");
  const [applied, setApplied] = useState(false);
  const isCandidate = session?.role === "candidate";

  useEffect(() => {
    api.getJob(id).then(setJob).catch((e) => setError(e.message));
    if (isCandidate) {
      api.feedback(Number(id), "view").catch(() => {});
      api.explain(id).then(setMatch).catch(() => {});
    }
  }, [id, isCandidate]);

  function apply() {
    api.feedback(job.id, "apply").catch(() => {});
    setApplied(true);
    if (job.apply_url) window.open(job.apply_url, "_blank", "noopener");
  }

  if (error) return <ErrorBox message={error} />;
  if (!job) return <Spinner />;

  return (
    <div className="grid gap-6 md:grid-cols-[2fr_1fr]">
      <article className="card p-7">
        <Link to="/jobs" className="text-sm text-muted hover:text-ink">← All jobs</Link>
        <h1 className="mt-3 text-3xl font-bold">{job.title}</h1>
        <div className="mt-2"><JobMeta job={job} /></div>
        {job.scam_score >= 0.3 && <div className="mt-4"><ScamBanner score={job.scam_score} reasons={job.scam_reasons} /></div>}
        <div className="mt-5"><SkillChips skills={job.skills} /></div>
        <div className="mt-6 whitespace-pre-line leading-relaxed text-ink/90">{job.description}</div>
        <p className="mt-6 text-sm text-muted">
          Minimum experience: {job.min_experience ? `${job.min_experience} years` : "Freshers welcome"}
          {job.contact_email && <> · Contact: {job.contact_email}</>}
        </p>
      </article>

      <aside className="space-y-4">
        {isCandidate && (
          <div className="card p-6">
            {match ? (
              <>
                <div className="flex items-center gap-4">
                  <MatchRing percent={match.explanation.match_percent} />
                  <h3 className="text-lg font-bold">Your match</h3>
                </div>
                <p className="mt-4 text-sm">{match.text}</p>
                <div className="mt-4 space-y-2">
                  <SkillChips skills={match.explanation.matched_skills} tone="good" />
                  <SkillChips skills={match.explanation.missing_skills} tone="bad" />
                </div>
              </>
            ) : (
              <p className="text-sm text-muted">Upload your resume on the Profile page to see your match.</p>
            )}
            <button className="btn-primary mt-5 w-full" onClick={apply} disabled={applied}>
              {applied ? "Marked as applied ✓" : job.apply_url ? "Apply on company site" : "Mark as applied"}
            </button>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <Link to={`/copilot?job=${job.id}`} className="btn-ghost !py-2">💬 Ask Copilot</Link>
              <Link to={`/interview/${job.id}`} className="btn-ghost !py-2">🎤 Interview prep</Link>
            </div>
          </div>
        )}
        {!session && (
          <div className="card p-6 text-sm">
            <p><Link to="/register" className="font-semibold text-brand">Sign up</Link> to see how well you match this job.</p>
          </div>
        )}
      </aside>
    </div>
  );
}
