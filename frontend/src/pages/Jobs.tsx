import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { auth, jobs, Job, setToken, User } from "../api";

export default function Jobs() {
  const nav = useNavigate();
  const [me, setMe] = useState<User | null>(null);
  const [items, setItems] = useState<Job[]>([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    auth
      .me()
      .then(setMe)
      .catch(() => {
        setToken(null);
        nav("/login");
      });
    jobs
      .list()
      .then((p) => setItems(p.items))
      .catch((ex) => setErr(ex instanceof Error ? ex.message : "Failed to load jobs"));
  }, [nav]);

  return (
    <div className="shell">
      <div className="top">
        <Link className="brand" to="/jobs">
          RecruitOps
        </Link>
        <div className="row">
          <span className="muted">{me?.email}</span>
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
      </div>
      <div className="row" style={{ marginBottom: "1rem" }}>
        <h1 style={{ margin: 0 }}>Jobs</h1>
        <Link to="/jobs/new">
          <button type="button">New job</button>
        </Link>
      </div>
      {err ? <p className="err">{err}</p> : null}
      {items.length === 0 ? (
        <p className="muted">No jobs yet. Create one to start a hiring pipeline.</p>
      ) : (
        <ul className="job-list">
          {items.map((j) => (
            <li key={j.id}>
              <Link to={`/jobs/${j.id}`}>
                <strong>{j.title}</strong>
                <div className="badge">{j.status}</div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
