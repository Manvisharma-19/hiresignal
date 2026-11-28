import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import RichText from "../components/RichText";
import { ErrorBox, JobMeta, PageTitle, Spinner } from "../components/ui";

const TYPE_STYLE = {
  technical: "bg-brand-soft text-brand",
  project: "bg-good-soft text-good",
  behavioral: "bg-warn-soft text-warn",
};

function QuestionCard({ q, jobId, sources }) {
  const [showSample, setShowSample] = useState(false);
  const [practice, setPractice] = useState(false);
  const [answer, setAnswer] = useState("");
  const [fb, setFb] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function getFeedback() {
    setBusy(true);
    setError("");
    try { setFb(await api.interviewFeedback(jobId, q.question, answer)); } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  return (
    <article className="card p-5">
      <div className="flex items-start gap-3">
        <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-paper text-sm font-bold">{q.id}</span>
        <div className="min-w-0 flex-1">
          <span className={`chip capitalize ${TYPE_STYLE[q.type] || "bg-paper text-muted"}`}>{q.type}</span>
          <h3 className="mt-2 text-lg font-bold" style={{ fontFamily: "var(--font-sans)" }}>{q.question}</h3>
          {q.why && <div className="mt-1 text-muted"><RichText text={`Why they ask: ${q.why}`} sources={sources} /></div>}

          <div className="mt-3 flex flex-wrap gap-2">
            <button className="btn-ghost !py-1.5" onClick={() => setShowSample(!showSample)}>{showSample ? "Hide" : "Show"} sample answer</button>
            <button className="btn-ghost !py-1.5" onClick={() => setPractice(!practice)}>✍️ Practice</button>
          </div>

          {showSample && (
            <div className="mt-3 rounded-xl bg-paper p-4"><RichText text={q.sample_answer} sources={sources} /></div>
          )}

          {practice && (
            <div className="mt-3 space-y-2">
              <textarea rows={5} className="input" placeholder="Type your answer like you'd say it. Try STAR: Situation, Task, Action, Result."
                value={answer} onChange={(e) => setAnswer(e.target.value)} maxLength={4000} />
              <div className="flex items-center gap-3">
                <button className="btn-primary !py-2" onClick={getFeedback} disabled={busy || answer.trim().length < 5}>
                  {busy ? "Reviewing…" : "Get feedback"}
                </button>
                <span className="text-xs text-muted">{answer.split(/\s+/).filter(Boolean).length} words</span>
              </div>
              <ErrorBox message={error} />
              {fb && (
                <div className="rounded-xl border border-line p-4 text-sm">
                  <p className="text-lg font-bold">
                    <span className="text-signal [text-shadow:0_0_1px_#10201f]">{"★".repeat(fb.score)}</span>
                    <span className="text-line">{"★".repeat(5 - fb.score)}</span> <span className="text-sm text-muted">{fb.score}/5</span>
                  </p>
                  {fb.strengths.length > 0 && <><p className="mt-2 font-semibold text-good">What worked</p><ul className="list-disc pl-5">{fb.strengths.map((s) => <li key={s}>{s}</li>)}</ul></>}
                  {fb.improvements.length > 0 && <><p className="mt-2 font-semibold text-warn">Improve</p><ul className="list-disc pl-5">{fb.improvements.map((s) => <li key={s}>{s}</li>)}</ul></>}
                  {fb.improved_answer && <><p className="mt-2 font-semibold">Stronger version</p><div className="rounded-lg bg-paper p-3"><RichText text={fb.improved_answer} sources={sources} /></div></>}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </article>
  );
}

export default function Interview() {
  const { id } = useParams();
  const [job, setJob] = useState(null);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  const load = () => {
    setData(null);
    setError("");
    api.interview(id).then(setData).catch((e) => setError(e.message));
  };

  useEffect(() => {
    api.getJob(id).then(setJob).catch((e) => setError(e.message));
    load();
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div>
      <Link to="/for-you" className="text-sm text-muted hover:text-ink">← Back to matches</Link>
      <PageTitle title="Interview prep"
        subtitle={job ? <span>Questions for <strong>{job.title}</strong> at {job.company}, built from the job description and your resume.</span> : " "}
        right={<div className="flex gap-2">
          {job && <Link to={`/copilot?job=${job.id}`} className="btn-ghost">💬 Ask Copilot</Link>}
          <button className="btn-primary" onClick={load} disabled={!data && !error}>New questions</button>
        </div>} />
      {job && <div className="mb-4"><JobMeta job={job} /></div>}
      {data?.mode === "basic" && (
        <p className="mb-4 rounded-xl bg-warn-soft px-4 py-3 text-sm text-warn">
          <strong>Basic mode:</strong> questions and answer outlines come from templates plus your resume. With a Groq API key you get full,
          personalised sample answers and detailed feedback.
        </p>
      )}
      <ErrorBox message={error} />
      {!data && !error && <Spinner label="Reading the job and your resume…" />}
      <div className="space-y-4">
        {data?.questions.map((q) => <QuestionCard key={`${q.id}-${q.question}`} q={q} jobId={Number(id)} sources={data.sources} />)}
      </div>
      {data && <p className="mt-6 text-xs text-muted">Tip: hover the coloured tags to see which part of your resume [R] or the job [J] an answer is based on.</p>}
    </div>
  );
}
