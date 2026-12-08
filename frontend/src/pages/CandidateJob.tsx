import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Job, applications, jobs } from "../api";

export default function CandidateJob() {
  const { id } = useParams();
  const nav = useNavigate();
  const [job, setJob] = useState<Job | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!id) return;
    jobs.get(id).then(setJob).catch((ex) => setErr(ex instanceof Error ? ex.message : "Not found"));
  }, [id]);

  async function apply() {
    if (!id) return;
    setBusy(true);
    setErr("");
    try {
      const row = await applications.apply(id);
      nav(`/portal/applications/${row.id}`);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Apply failed");
    } finally {
      setBusy(false);
    }
  }

  if (!job && !err) return <div className="shell muted">Loading…</div>;

  return (
    <div className="shell">
      <p>
        <Link to="/portal">← Portal</Link>
      </p>
      {job ? (
        <>
          <h1>{job.title}</h1>
          <div className="card">
            <pre className="desc">{job.description}</pre>
          </div>
          <p>
            <button type="button" disabled={busy} onClick={apply}>
              {busy ? "Applying…" : "Apply"}
            </button>
          </p>
        </>
      ) : null}
      {err ? <p className="err">{err}</p> : null}
    </div>
  );
}
