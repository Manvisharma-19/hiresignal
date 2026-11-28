import { Link, Navigate, NavLink, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Landing from "./pages/Landing";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Profile from "./pages/Profile";
import Recommendations from "./pages/Recommendations";
import SkillGap from "./pages/SkillGap";
import Jobs from "./pages/Jobs";
import JobDetail from "./pages/JobDetail";
import RecruiterDashboard from "./pages/RecruiterDashboard";
import Shortlist from "./pages/Shortlist";
import Copilot from "./pages/Copilot";
import Interview from "./pages/Interview";

function Logo() {
  return (
    <Link to="/" className="flex items-center gap-2">
      <span className="grid h-8 w-8 place-items-center rounded-lg bg-brand">
        <svg viewBox="0 0 32 32" className="h-5 w-5" aria-hidden="true">
          <path d="M5 21 L11 14 L17 18 L27 8" stroke="#e8ff7a" strokeWidth="3.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
      <span className="font-display text-lg font-bold" style={{ fontFamily: "var(--font-display)" }}>HireSignal</span>
    </Link>
  );
}

function Nav() {
  const { session, logout } = useAuth();
  const link = ({ isActive }) =>
    `rounded-lg px-3 py-2 text-sm font-medium ${isActive ? "bg-brand-soft text-brand" : "text-muted hover:text-ink"}`;
  return (
    <header className="sticky top-0 z-10 border-b border-line bg-paper/90 backdrop-blur">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <Logo />
        <nav className="flex flex-wrap items-center gap-1">
          <NavLink to="/jobs" className={link}>Browse jobs</NavLink>
          {session?.role === "candidate" && (
            <>
              <NavLink to="/for-you" className={link}>For you</NavLink>
              <NavLink to="/copilot" className={link}>Copilot</NavLink>
              <NavLink to="/skill-gap" className={link}>Skill gap</NavLink>
              <NavLink to="/profile" className={link}>Profile</NavLink>
            </>
          )}
          {session?.role === "recruiter" && <NavLink to="/recruiter" className={link}>Dashboard</NavLink>}
          {session ? (
            <button onClick={logout} className="btn-ghost ml-2 !py-2">Log out</button>
          ) : (
            <>
              <NavLink to="/login" className={link}>Log in</NavLink>
              <Link to="/register" className="btn-primary ml-1 !py-2">Sign up</Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}

// Only lets logged-in users of the right role see a page
function Protected({ role, children }) {
  const { session } = useAuth();
  if (!session) return <Navigate to="/login" replace />;
  if (role && session.role !== role) return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  return (
    <div className="min-h-screen">
      <Nav />
      <main className="mx-auto max-w-6xl px-4 py-8">
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/jobs" element={<Jobs />} />
          <Route path="/jobs/:id" element={<JobDetail />} />
          <Route path="/profile" element={<Protected role="candidate"><Profile /></Protected>} />
          <Route path="/for-you" element={<Protected role="candidate"><Recommendations /></Protected>} />
          <Route path="/copilot" element={<Protected role="candidate"><Copilot /></Protected>} />
          <Route path="/interview/:id" element={<Protected role="candidate"><Interview /></Protected>} />
          <Route path="/skill-gap" element={<Protected role="candidate"><SkillGap /></Protected>} />
          <Route path="/recruiter" element={<Protected role="recruiter"><RecruiterDashboard /></Protected>} />
          <Route path="/recruiter/jobs/:id" element={<Protected role="recruiter"><Shortlist /></Protected>} />
          <Route path="*" element={<p className="text-muted">Page not found.</p>} />
        </Routes>
      </main>
      <footer className="border-t border-line py-6 text-center text-xs text-muted">
        HireSignal · Sample jobs use fictional companies · Built with FastAPI, PostgreSQL + pgvector, LightGBM, RAG and React
      </footer>
    </div>
  );
}
