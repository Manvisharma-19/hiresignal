import { useEffect, useState } from "react";
import { api } from "../api";
import LearningPlan from "../components/LearningPlan";
import { Empty, ErrorBox, PageTitle, Spinner } from "../components/ui";

export default function SkillGap() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.skillGap().then(setData).catch((e) => setError(e.message));
  }, []);

  if (error.includes("Upload your resume"))
    return <Empty title="Upload your resume first" action={{ to: "/profile", label: "Go to profile" }}>We need your skills to find your gaps.</Empty>;
  if (error) return <ErrorBox message={error} />;
  if (!data) return <Spinner label="Finding your highest-impact skills..." />;

  const max = Math.max(1, ...data.suggestions.map((s) => s.demand));
  return (
    <div>
      <PageTitle title="Your skill-gap roadmap"
        subtitle={`Out of ${data.relevant_jobs_considered} jobs relevant to you, you're a strong match (70%+ of skills) for ${data.current_strong_matches}.`} />

      <div className="grid gap-4 md:grid-cols-[2fr_1fr]">
        <div className="card divide-y divide-line">
          {data.suggestions.map((s, i) => (
            <div key={s.skill} className="flex items-center gap-4 p-5">
              <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-full font-bold ${i < 3 ? "bg-signal text-ink" : "bg-paper text-muted"}`}>{i + 1}</span>
              <div className="flex-1">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="text-lg font-bold">{s.skill}</h3>
                  <span className="text-sm font-semibold text-good">
                    {s.jobs_unlocked > 0 ? `+${s.jobs_unlocked} strong match${s.jobs_unlocked > 1 ? "es" : ""}` : "Builds toward more matches"}
                  </span>
                </div>
                <div className="mt-2 h-2 rounded-full bg-paper">
                  <div className="h-2 rounded-full bg-brand" style={{ width: `${(s.demand / max) * 100}%` }} />
                </div>
                <p className="mt-1 text-xs text-muted">Asked for in {s.demand} of your relevant jobs</p>
              </div>
            </div>
          ))}
          {!data.suggestions.length && <p className="p-6 text-muted">No gaps found. Nice!</p>}
        </div>
        <div className="card h-fit bg-brand p-6 text-white">
          <h3 className="text-lg font-bold">How to read this</h3>
          <p className="mt-2 text-sm text-white/80">
            Skills are ranked by how many extra jobs would become a <em>strong match</em> if you learned them,
            then by how often they're asked for. Start with the top 3.
          </p>
          <p className="mt-3 text-sm text-white/80">After learning one, add it on your Profile page and this roadmap updates.</p>
        </div>
      </div>
      <LearningPlan />
    </div>
  );
}
