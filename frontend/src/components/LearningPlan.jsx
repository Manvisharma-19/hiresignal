import { useState } from "react";
import { api, storage } from "../api";
import RichText, { SourceList } from "./RichText";
import { ErrorBox, Spinner } from "./ui";

// One skill: why it matters, a week-by-week plan you can tick off, a project idea, resources and a Q&A box.
function SkillCard({ item }) {
  const key = `plan-progress-${item.skill}`;
  const [done, setDone] = useState(() => storage.get(key) || []);
  const [q, setQ] = useState("");
  const [answer, setAnswer] = useState(null);
  const [busy, setBusy] = useState(false);

  const toggle = (i) => {
    const next = done.includes(i) ? done.filter((x) => x !== i) : [...done, i];
    setDone(next);
    storage.set(key, next);
  };

  async function ask(e) {
    e.preventDefault();
    if (!q.trim()) return;
    setBusy(true);
    try { setAnswer(await api.learnAsk(item.skill, q)); } catch (err) { setAnswer({ answer: `⚠ ${err.message}`, sources: [] }); } finally { setBusy(false); }
  }

  const pct = item.plan.length ? Math.round((done.length / item.plan.length) * 100) : 0;
  return (
    <article className="card p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-2xl font-bold">{item.skill}</h3>
        {item.jobs_unlocked > 0 && <span className="chip bg-good-soft text-good">+{item.jobs_unlocked} strong match{item.jobs_unlocked > 1 ? "es" : ""}</span>}
      </div>
      <p className="mt-2 text-sm">{item.summary}</p>
      {item.why && <p className="mt-1 text-sm text-muted"><strong>Why employers care:</strong> {item.why}</p>}
      {item.concepts.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">{item.concepts.map((c) => <span key={c} className="chip bg-paper text-muted">{c}</span>)}</div>
      )}

      <div className="mt-5">
        <div className="flex items-center justify-between text-sm">
          <p className="font-semibold">Study plan</p>
          <span className="text-muted">{pct}% done</span>
        </div>
        <div className="mt-1 h-1.5 rounded-full bg-paper"><div className="h-1.5 rounded-full bg-good transition-all" style={{ width: `${pct}%` }} /></div>
        <ul className="mt-3 space-y-2">
          {item.plan.map((step, i) => (
            <li key={i}>
              <label className="flex cursor-pointer items-start gap-2 text-sm">
                <input type="checkbox" className="mt-1" checked={done.includes(i)} onChange={() => toggle(i)} />
                <span className={done.includes(i) ? "text-muted line-through" : ""}>{step}</span>
              </label>
            </li>
          ))}
        </ul>
      </div>

      <div className="mt-4 rounded-xl bg-brand-soft p-4 text-sm">
        <p className="font-semibold text-brand">🛠 Portfolio project</p>
        <p className="mt-1">{item.project}</p>
      </div>

      {item.resources.length > 0 && (
        <div className="mt-4 text-sm">
          <p className="font-semibold">Free resources</p>
          <ul className="mt-1 space-y-1">{item.resources.map((r) => (
            <li key={r.url}><a href={r.url} target="_blank" rel="noopener noreferrer" className="text-brand underline">{r.title} ↗</a></li>
          ))}</ul>
        </div>
      )}

      <form onSubmit={ask} className="mt-5 flex gap-2">
        <input className="input" placeholder={`Ask about ${item.skill}…`} value={q} onChange={(e) => setQ(e.target.value)} maxLength={1000} />
        <button className="btn-ghost" disabled={busy || !q.trim()}>{busy ? "…" : "Ask"}</button>
      </form>
      {answer && (
        <div className="mt-3 rounded-xl border border-line p-4">
          <RichText text={answer.answer} sources={answer.sources} />
          <SourceList sources={answer.sources} />
        </div>
      )}
    </article>
  );
}

export default function LearningPlan() {
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function build() {
    setBusy(true);
    setError("");
    try { setPlan(await api.learningPlan()); } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  return (
    <section className="mt-10">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold">Your learning plan</h2>
          <p className="text-sm text-muted">A study plan, a portfolio project and free resources for your top 3 skills. Tick steps off as you go.</p>
        </div>
        <button className="btn-primary" onClick={build} disabled={busy}>{plan ? "Refresh plan" : "Build my learning plan"}</button>
      </div>
      <ErrorBox message={error} />
      {busy && <Spinner label="Building your plan…" />}
      {plan && <div className="grid items-start gap-4 lg:grid-cols-2">{plan.skills.map((s) => <SkillCard key={s.skill} item={s} />)}</div>}
    </section>
  );
}
