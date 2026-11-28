import { Link } from "react-router-dom";
import { useAuth } from "../auth";

const FEATURES = [
  { title: "Matches that explain themselves", text: "See exactly which skills you have, which you're missing, and why a job ranked where it did." },
  { title: "Your skill-gap roadmap", text: "Find the 3 skills that would unlock the most extra jobs for you, ranked by real demand." },
  { title: "Fake-job protection", text: "Postings that ask for fees, use WhatsApp-only contact or promise unreal pay get flagged before you apply." },
  { title: "AI Career Copilot", text: "Ask about any job, prep for interviews and get learning plans. Answers cite your own resume, so nothing is made up." },
];

const STEPS = [
  ["Upload your resume", "We pull out your skills, education, experience and city."],
  ["Find similar jobs", "Search by meaning and by skills to get ~200 relevant jobs."],
  ["Rank the best ones", "A LightGBM ranking model orders them and explains its decision."],
];

export default function Landing() {
  const { session } = useAuth();
  const cta = session?.role === "candidate" ? "/for-you" : session?.role === "recruiter" ? "/recruiter" : "/register";
  return (
    <div className="space-y-16">
      <section className="grid items-center gap-10 pt-4 md:grid-cols-[1.2fr_1fr]">
        <div>
          <span className="chip bg-signal text-ink">For freshers and early-career engineers</span>
          <h1 className="mt-4 text-5xl font-bold leading-[1.05] md:text-6xl">
            Stop guessing why you're <span className="underline decoration-signal decoration-8 underline-offset-4">not a match.</span>
          </h1>
          <p className="mt-5 max-w-xl text-lg text-muted">
            HireSignal reads your resume, ranks jobs with machine learning, tells you exactly what's missing,
            and warns you about fake postings before you waste a rupee.
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <Link to={cta} className="btn-primary !px-6 !py-3 text-base">{session ? "Go to my matches" : "Get my matches free"}</Link>
            <Link to="/jobs" className="btn-ghost !px-6 !py-3 text-base">Browse jobs</Link>
          </div>
        </div>
        <div className="card p-5 shadow-[0_20px_60px_-30px_rgba(15,61,62,.45)]">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted">Example match</p>
          <div className="mt-3 flex items-start justify-between gap-4">
            <div>
              <h3 className="text-xl font-bold">GenAI Engineer Intern</h3>
              <p className="text-sm text-muted">Tessellate AI · Bengaluru · ₹3.2 LPA stipend</p>
            </div>
            <span className="grid h-14 w-14 place-items-center rounded-full border-[5px] border-good text-sm font-bold">82%</span>
          </div>
          <div className="mt-4 flex flex-wrap gap-1.5">
            {["Python", "LangChain", "LLMs", "FastAPI"].map((s) => <span key={s} className="chip bg-good-soft text-good">✓ {s}</span>)}
            <span className="chip bg-bad-soft text-bad">+ RAG</span>
          </div>
          <ul className="mt-4 space-y-1 text-sm text-muted">
            <li>✓ You have most of the required skills</li>
            <li>✓ Job title matches the role you want</li>
            <li>✗ Learn RAG to become a strong match</li>
          </ul>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {FEATURES.map((f) => (
          <div key={f.title} className="card p-6">
            <h3 className="text-lg font-bold">{f.title}</h3>
            <p className="mt-2 text-sm text-muted">{f.text}</p>
          </div>
        ))}
      </section>

      <section className="card bg-brand p-8 text-white">
        <h2 className="text-2xl font-bold">How the recommender works</h2>
        <div className="mt-6 grid gap-6 md:grid-cols-3">
          {STEPS.map(([t, d], i) => (
            <div key={t}>
              <span className="grid h-8 w-8 place-items-center rounded-full bg-signal font-bold text-ink">{i + 1}</span>
              <h3 className="mt-3 font-bold">{t}</h3>
              <p className="mt-1 text-sm text-white/75">{d}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
