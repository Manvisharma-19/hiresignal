import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import RichText, { SourceList } from "../components/RichText";
import { Empty, PageTitle } from "../components/ui";

const JOB_PROMPTS = [
  "Am I a good fit for this job?",
  "Which of my projects should I highlight for this role?",
  "Explain this role in simple words. What will I actually do?",
  "Rewrite two of my resume bullets to fit this job (don't invent anything).",
  "Is this job posting safe?",
];
const GENERAL_PROMPTS = [
  "What kind of roles suit my profile best?",
  "What are my strongest skills, based on my resume?",
  "How do I spot a fake job offer?",
  "How should I answer 'Tell me about yourself'?",
];

export default function Copilot() {
  const [params, setParams] = useSearchParams();
  const jobId = params.get("job") ? Number(params.get("job")) : null;
  const [jobs, setJobs] = useState([]);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [aiEnabled, setAiEnabled] = useState(null);
  const [needResume, setNeedResume] = useState(false);
  const endRef = useRef(null);

  useEffect(() => {
    api.copilotStatus().then((s) => setAiEnabled(s.ai_enabled)).catch(() => setAiEnabled(false));
    api.recommendations(true)
      .then((recs) => setJobs(recs.slice(0, 20).map((r) => r.job)))
      .catch((e) => { if (e.message.includes("Upload your resume")) setNeedResume(true); });
  }, []);

  // keep the selected job in the list even if it isn't in the top recommendations
  useEffect(() => {
    if (jobId && jobs.length && !jobs.some((j) => j.id === jobId))
      api.getJob(jobId).then((j) => setJobs((list) => [j, ...list])).catch(() => {});
  }, [jobId, jobs]);

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages, busy]);

  const selectJob = (id) => {
    setMessages([]);
    setParams(id ? { job: id } : {});
  };

  async function send(question) {
    const q = question.trim();
    if (!q || busy) return;
    const history = messages.map(({ role, content }) => ({ role, content })).slice(-6);
    setMessages((m) => [...m, { role: "user", content: q }]);
    setInput("");
    setBusy(true);
    try {
      const r = await api.copilotAsk(q, jobId, history);
      setMessages((m) => [...m, { role: "assistant", content: r.answer, sources: r.sources, mode: r.mode }]);
    } catch (e) {
      setMessages((m) => [...m, { role: "assistant", content: `⚠ ${e.message}`, sources: [], error: true }]);
    } finally {
      setBusy(false);
    }
  }

  if (needResume)
    return <Empty title="Upload your resume first" action={{ to: "/profile", label: "Go to profile" }}>The Copilot answers using your own resume, so it needs one to work.</Empty>;

  const selected = jobs.find((j) => j.id === jobId);
  const prompts = jobId ? JOB_PROMPTS : GENERAL_PROMPTS;

  return (
    <div>
      <PageTitle title="Career Copilot"
        subtitle="Ask anything about your fit, your resume or a job. Every answer cites your resume [R], the job [J] or our guides [L]." />

      {aiEnabled === false && (
        <div className="mb-4 rounded-xl bg-warn-soft px-4 py-3 text-sm text-warn">
          <strong>Basic mode:</strong> answers show the most relevant facts and sources. Add a free Groq API key on the server
          (GROQ_API_KEY) for full written answers.
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_2.2fr]">
        <aside className="space-y-4">
          <div className="card p-5">
            <label className="label" htmlFor="job">Talk about a job</label>
            <select id="job" className="input" value={jobId || ""} onChange={(e) => selectJob(e.target.value ? Number(e.target.value) : null)}>
              <option value="">General career questions</option>
              {jobs.map((j) => <option key={j.id} value={j.id}>{j.title} · {j.company}</option>)}
            </select>
            {selected && (
              <div className="mt-3 space-y-2 text-sm">
                <Link to={`/jobs/${selected.id}`} className="block text-brand underline">View job</Link>
                <Link to={`/interview/${selected.id}`} className="btn-ghost w-full">🎤 Practice interview for this job</Link>
              </div>
            )}
          </div>
          <div className="card p-5">
            <p className="label">Try asking</p>
            <div className="flex flex-col gap-2">
              {prompts.map((p) => (
                <button key={p} onClick={() => send(p)} disabled={busy}
                  className="rounded-xl border border-line bg-paper px-3 py-2 text-left text-sm hover:border-brand disabled:opacity-50">
                  {p}
                </button>
              ))}
            </div>
          </div>
        </aside>

        <section className="card flex min-h-[520px] flex-col">
          <div className="flex-1 space-y-4 overflow-y-auto p-5" style={{ maxHeight: "62vh" }}>
            {!messages.length && (
              <div className="grid h-full place-items-center py-16 text-center text-muted">
                <div>
                  <p className="text-3xl">💬</p>
                  <p className="mt-2 font-semibold text-ink">{selected ? `Ask about ${selected.title}` : "Ask your first question"}</p>
                  <p className="mt-1 text-sm">Hover over the coloured tags in answers to see the exact source.</p>
                </div>
              </div>
            )}
            {messages.map((m, i) =>
              m.role === "user" ? (
                <div key={i} className="ml-auto max-w-[85%] rounded-2xl rounded-br-sm bg-brand px-4 py-2.5 text-sm text-white">{m.content}</div>
              ) : (
                <div key={i} className={`max-w-[92%] rounded-2xl rounded-bl-sm border px-4 py-3 ${m.error ? "border-bad-soft bg-bad-soft text-bad" : "border-line bg-card"}`}>
                  <RichText text={m.content} sources={m.sources} />
                  <SourceList sources={m.sources} />
                </div>
              )
            )}
            {busy && <div className="flex items-center gap-2 text-sm text-muted"><span className="h-4 w-4 animate-spin rounded-full border-2 border-line border-t-brand" /> Reading your resume and the job…</div>}
            <div ref={endRef} />
          </div>
          <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="flex gap-2 border-t border-line p-4">
            <input className="input" placeholder={selected ? "e.g. What should I say about my lack of Docker experience?" : "Ask about your resume, roles, interviews…"}
              value={input} onChange={(e) => setInput(e.target.value)} maxLength={1000} />
            <button className="btn-primary" disabled={busy || !input.trim()}>Send</button>
          </form>
        </section>
      </div>
    </div>
  );
}
