import { FormEvent, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Application, Job, ResumeOut, applications, auth, jobs, resumes, setToken } from "../api";

export default function Portal() {
  const nav = useNavigate();
  const [openJobs, setOpenJobs] = useState<Job[]>([]);
  const [apps, setApps] = useState<Application[]>([]);
  const [resume, setResume] = useState<ResumeOut | null>(null);
  const [err, setErr] = useState("");

  function load() {
    jobs.list().then((p) => setOpenJobs(p.items)).catch(() => setOpenJobs([]));
    applications.mine().then((p) => setApps(p.items)).catch(() => setApps([]));
    resumes.me().then(setResume).catch(() => setResume(null));
  }

  useEffect(() => {
    auth
      .me()
      .then((me) => {
        if (me.role !== "candidate") nav("/jobs");
      })
      .catch(() => {
        setToken(null);
        nav("/login");
      });
    load();
  }, [nav]);

  async function onUpload(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const input = e.currentTarget.elements.namedItem("file") as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    setErr("");
    try {
      setResume(await resumes.upload(file));
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Upload failed");
    }
  }

  return (
    <div className="shell">
      <div className="top">
        <Link className="brand" to="/portal">
          RecruitOps
        </Link>
        <button
          className="secondary"
          type="button"
          onClick={() => {
            setToken(null);
            nav("/login");
          }}
        >
          Sign out
        </button>
      </div>
      <h1>Candidate portal</h1>
      {err ? <p className="err">{err}</p> : null}
      <section className="card" style={{ marginBottom: "1rem" }}>
        <h2>Resume</h2>
        <p className="muted">
          {resume
            ? `Status ${resume.status}${resume.profile?.skills?.length ? ` · ${resume.profile.skills.join(", ")}` : ""}`
            : "No resume uploaded yet."}
        </p>
        <form className="stack" onSubmit={onUpload} style={{ maxWidth: 420 }}>
          <input name="file" type="file" accept="application/pdf" required />
          <button type="submit">Upload PDF</button>
        </form>
      </section>
      <h2>Open jobs</h2>
      {openJobs.length === 0 ? (
        <p className="muted">No open jobs.</p>
      ) : (
        <ul className="job-list">
          {openJobs.map((j) => (
            <li key={j.id}>
              <Link to={`/portal/jobs/${j.id}`}>
                <strong>{j.title}</strong>
                <div className="badge">{j.status}</div>
              </Link>
            </li>
          ))}
        </ul>
      )}
      <h2>My applications</h2>
      {apps.length === 0 ? (
        <p className="muted">None yet.</p>
      ) : (
        <ul className="job-list">
          {apps.map((a) => (
            <li key={a.id}>
              <Link to={`/portal/applications/${a.id}`}>
                <strong>{a.status}</strong>
                <div className="badge">{a.pending_action || a.current_stage}</div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
