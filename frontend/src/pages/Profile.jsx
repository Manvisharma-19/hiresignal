import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { ErrorBox, PageTitle, Spinner } from "../components/ui";

export default function Profile() {
  const [profile, setProfile] = useState(null);
  const [draft, setDraft] = useState(null);
  const [newSkill, setNewSkill] = useState("");
  const [status, setStatus] = useState({ busy: false, error: "", saved: false });
  const fileRef = useRef();

  useEffect(() => {
    api.getProfile().then((p) => { setProfile(p); setDraft(p); }).catch((e) => setStatus((s) => ({ ...s, error: e.message })));
  }, []);

  async function upload(file) {
    if (!file) return;
    setStatus({ busy: true, error: "", saved: false });
    try {
      const p = await api.uploadResume(file);
      setProfile(p);
      setDraft(p);
      setStatus({ busy: false, error: "", saved: true });
    } catch (e) {
      setStatus({ busy: false, error: e.message, saved: false });
    }
  }

  async function save() {
    setStatus({ busy: true, error: "", saved: false });
    try {
      const p = await api.updateProfile({
        skills: draft.skills, location: draft.location, preferred_role: draft.preferred_role,
        years_experience: Number(draft.years_experience) || 0, education: draft.education,
      });
      setProfile(p);
      setDraft(p);
      setStatus({ busy: false, error: "", saved: true });
    } catch (e) {
      setStatus({ busy: false, error: e.message, saved: false });
    }
  }

  const addSkill = (e) => {
    e.preventDefault();
    const s = newSkill.trim();
    if (s && !draft.skills.includes(s)) setDraft({ ...draft, skills: [...draft.skills, s] });
    setNewSkill("");
  };

  if (!draft) return status.error ? <ErrorBox message={status.error} /> : <Spinner />;

  return (
    <div>
      <PageTitle title="Your profile" subtitle="Upload a resume and we'll fill this in. You can edit anything." />

      <div className="card mb-6 flex flex-wrap items-center justify-between gap-4 border-dashed p-6">
        <div>
          <h3 className="text-lg font-bold">{profile.has_resume ? "Resume uploaded ✓" : "Upload your resume"}</h3>
          <p className="text-sm text-muted">PDF or TXT, max 5 MB. Text-based PDFs work best (not scanned images).</p>
        </div>
        <input ref={fileRef} type="file" accept=".pdf,.txt" className="hidden" onChange={(e) => upload(e.target.files[0])} />
        <button className="btn-primary" disabled={status.busy} onClick={() => fileRef.current.click()}>
          {status.busy ? "Reading resume..." : profile.has_resume ? "Replace resume" : "Choose file"}
        </button>
      </div>

      <div className="grid gap-6 md:grid-cols-[2fr_1fr]">
        <div className="card p-6">
          <h3 className="font-bold">Skills ({draft.skills.length})</h3>
          <p className="text-sm text-muted">Click a skill to remove it. Typos are fixed automatically when saved.</p>
          <div className="mt-4 flex flex-wrap gap-2">
            {draft.skills.map((s) => (
              <button key={s} onClick={() => setDraft({ ...draft, skills: draft.skills.filter((x) => x !== s) })}
                className="chip bg-brand-soft text-brand hover:bg-bad-soft hover:text-bad" title="Remove">
                {s} ×
              </button>
            ))}
            {!draft.skills.length && <span className="text-sm text-muted">No skills yet.</span>}
          </div>
          <form onSubmit={addSkill} className="mt-4 flex gap-2">
            <input className="input" placeholder="Add a skill, e.g. Docker" value={newSkill} onChange={(e) => setNewSkill(e.target.value)} />
            <button className="btn-ghost">Add</button>
          </form>
        </div>

        <div className="card space-y-4 p-6">
          {[["preferred_role", "Role you want", "text"], ["location", "City", "text"],
            ["years_experience", "Years of experience", "number"], ["education", "Education", "text"]].map(([k, label, type]) => (
            <div key={k}>
              <label className="label" htmlFor={k}>{label}</label>
              <input id={k} type={type} step="0.5" min="0" className="input" value={draft[k] ?? ""}
                onChange={(e) => setDraft({ ...draft, [k]: e.target.value })} />
            </div>
          ))}
        </div>
      </div>

      <div className="mt-6 flex flex-wrap items-center gap-3">
        <button className="btn-primary" onClick={save} disabled={status.busy}>Save profile</button>
        {profile.has_resume || profile.skills.length ? <Link to="/for-you" className="btn-ghost">See my matches →</Link> : null}
        {status.saved && <span className="text-sm text-good">Saved ✓</span>}
      </div>
      <div className="mt-4"><ErrorBox message={status.error} /></div>
    </div>
  );
}
