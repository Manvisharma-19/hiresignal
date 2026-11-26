// Small reusable UI pieces.
import { Link } from "react-router-dom";

export function MatchRing({ percent }) {
  const color = percent >= 70 ? "var(--color-good)" : percent >= 45 ? "var(--color-warn)" : "var(--color-bad)";
  const r = 22, c = 2 * Math.PI * r;
  return (
    <div className="relative h-16 w-16 shrink-0" title={`${percent}% match`}>
      <svg viewBox="0 0 56 56" className="h-16 w-16 -rotate-90">
        <circle cx="28" cy="28" r={r} stroke="var(--color-line)" strokeWidth="6" fill="none" />
        <circle cx="28" cy="28" r={r} stroke={color} strokeWidth="6" fill="none" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - percent / 100)} />
      </svg>
      <span className="absolute inset-0 grid place-items-center text-sm font-bold">{percent}%</span>
    </div>
  );
}

export function SkillChips({ skills, tone = "neutral", max = 99 }) {
  const tones = {
    good: "bg-good-soft text-good",
    bad: "bg-bad-soft text-bad",
    neutral: "bg-brand-soft text-brand",
  };
  if (!skills?.length) return null;
  const shown = skills.slice(0, max);
  return (
    <div className="flex flex-wrap gap-1.5">
      {shown.map((s) => (
        <span key={s} className={`chip ${tones[tone]}`}>{tone === "good" ? "✓ " : tone === "bad" ? "+ " : ""}{s}</span>
      ))}
      {skills.length > max && <span className="chip bg-paper text-muted">+{skills.length - max} more</span>}
    </div>
  );
}

export function ScamBanner({ score, reasons, compact = false }) {
  if (score < 0.3) return null;
  const danger = score >= 0.5;
  return (
    <div className={`rounded-xl px-3 py-2 text-sm ${danger ? "bg-bad-soft text-bad" : "bg-warn-soft text-warn"}`}>
      <strong>{danger ? "⚠ Likely fake job" : "Be careful"}</strong>
      {!compact && reasons?.length > 0 && (
        <ul className="mt-1 list-disc pl-5">{reasons.map((r) => <li key={r}>{r}</li>)}</ul>
      )}
      {compact && <span> · {Math.round(score * 100)}% risk</span>}
    </div>
  );
}

export function Salary({ job }) {
  if (!job.salary_min && !job.salary_max) return <span>Salary not disclosed</span>;
  const unit = job.job_type === "internship" ? "LPA (stipend)" : "LPA";
  if (job.salary_min && job.salary_max && job.salary_min !== job.salary_max)
    return <span>₹{job.salary_min}–{job.salary_max} {unit}</span>;
  return <span>₹{job.salary_max || job.salary_min} {unit}</span>;
}

export function JobMeta({ job }) {
  return (
    <div className="flex flex-wrap gap-x-3 gap-y-1 text-sm text-muted">
      <span>{job.company}</span>
      <span>·</span>
      <span>{job.remote ? "Remote" : job.location || "Location not given"}</span>
      <span>·</span>
      <span className="capitalize">{job.job_type}</span>
      <span>·</span>
      <Salary job={job} />
    </div>
  );
}

export function Spinner({ label = "Loading..." }) {
  return (
    <div className="flex items-center gap-3 py-10 text-muted">
      <span className="h-5 w-5 animate-spin rounded-full border-2 border-line border-t-brand" />
      {label}
    </div>
  );
}

export function ErrorBox({ message }) {
  if (!message) return null;
  return <div className="rounded-xl bg-bad-soft px-4 py-3 text-sm text-bad">{message}</div>;
}

export function Empty({ title, children, action }) {
  return (
    <div className="card p-10 text-center">
      <h3 className="text-xl font-bold">{title}</h3>
      <p className="mx-auto mt-2 max-w-md text-sm text-muted">{children}</p>
      {action && <Link to={action.to} className="btn-primary mt-5">{action.label}</Link>}
    </div>
  );
}

export function PageTitle({ title, subtitle, right }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-3xl font-bold md:text-4xl">{title}</h1>
        {subtitle && <p className="mt-1 text-muted">{subtitle}</p>}
      </div>
      {right}
    </div>
  );
}
