import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { ErrorBox } from "../components/ui";

export default function Register() {
  const { register } = useAuth();
  const nav = useNavigate();
  const [form, setForm] = useState({ full_name: "", email: "", password: "", role: "candidate" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const s = await register(form);
      nav(s.role === "recruiter" ? "/recruiter" : "/profile");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-md">
      <div className="card p-8">
        <h1 className="text-3xl font-bold">Create your account</h1>
        <form onSubmit={submit} className="mt-6 space-y-4">
          <div className="grid grid-cols-2 gap-2">
            {[["candidate", "I'm looking for a job"], ["recruiter", "I'm hiring"]].map(([value, text]) => (
              <button type="button" key={value} onClick={() => setForm({ ...form, role: value })}
                className={`rounded-xl border px-3 py-3 text-sm font-semibold ${form.role === value ? "border-brand bg-brand-soft text-brand" : "border-line bg-card text-muted"}`}>
                {text}
              </button>
            ))}
          </div>
          <div>
            <label className="label" htmlFor="name">Full name</label>
            <input id="name" className="input" value={form.full_name} onChange={set("full_name")} required />
          </div>
          <div>
            <label className="label" htmlFor="email">Email</label>
            <input id="email" type="email" className="input" value={form.email} onChange={set("email")} required />
          </div>
          <div>
            <label className="label" htmlFor="password">Password (min 6 characters)</label>
            <input id="password" type="password" minLength={6} className="input" value={form.password} onChange={set("password")} required />
          </div>
          <ErrorBox message={error} />
          <button className="btn-primary w-full" disabled={busy}>{busy ? "Creating..." : "Create account"}</button>
        </form>
        <p className="mt-5 text-center text-sm text-muted">
          Already have an account? <Link to="/login" className="font-semibold text-brand">Log in</Link>
        </p>
      </div>
    </div>
  );
}
