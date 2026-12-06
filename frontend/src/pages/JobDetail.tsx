import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Application, Job, applications, jobs } from "../api";

export default function JobDetail() {
  const { id } = useParams();
  const [job, setJob] = useState<Job | null>(null);
  const [apps, setApps] = useState<Application[]>([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!id) return;
    jobs
      .get(id)
      .then(setJob)
      .catch((ex) => setErr(ex instanceof Error ? ex.message : "Not found"));
    applications
      .list(id)
      .then((p) => setApps(p.items))
      .catch(() => setApps([]));
  }, [id]);

  async function openJob() {
    if (!id) return;
    try {
      setJob(await jobs.update(id, { status: "open" }));
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Update failed");
    }
  }

  if (err) return <div className="shell err">{err}</div>;
  if (!job) return <div className="shell muted">Loading…</div>;

  return (
    <div className="shell">
      <p>
        <Link to="/jobs">← Jobs</Link>
      </p>
      <div className="row">
        <h1 style={{ margin: 0 }}>{job.title}</h1>
        <span className="badge">{job.status}</span>
      </div>
      {job.status === "draft" ? (
        <p>
          <button type="button" onClick={openJob}>
            Open for applications
          </button>
        </p>
      ) : null}
      <div className="card">
        <pre className="desc">{job.description}</pre>
      </div>
      <p>
        <Link to={`/jobs/${job.id}/rankings`}>View rankings</Link>
      </p>
      <h2>Applications</h2>
      {apps.length === 0 ? (
        <p className="muted">None yet. Candidates apply via POST /jobs/{"{id}"}/apply.</p>
      ) : (
        <ul className="job-list">
          {apps.map((a) => (
            <li key={a.id}>
              <Link to={`/applications/${a.id}`}>
                <strong>{a.id.slice(0, 8)}…</strong>
                <div className="badge">{a.status}</div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
