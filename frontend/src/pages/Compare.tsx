import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { CompareOut, Job, jobs } from "../api";

export default function Compare() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const ids = (params.get("ids") || "").split(",").filter(Boolean);
  const [job, setJob] = useState<Job | null>(null);
  const [data, setData] = useState<CompareOut | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!id) return;
    jobs.get(id).then(setJob).catch(() => setJob(null));
    if (ids.length < 2) {
      setErr("Pick at least two applicants on the rankings page.");
      return;
    }
    jobs
      .compare(id, ids)
      .then(setData)
      .catch((ex) => setErr(ex instanceof Error ? ex.message : "Compare failed"));
  }, [id, params]);

  return (
    <div className="shell wide">
      <p>
        <Link to={`/jobs/${id}/rankings`}>← Rankings</Link>
        {job ? ` · ${job.title}` : ""}
      </p>
      <h1>Compare</h1>
      {err ? <p className="err">{err}</p> : null}
      {!data && !err ? <p className="muted">Loading…</p> : null}
      {data ? (
        <>
          <p className="muted">
            Numbers are from ScoringService. The paragraph is an AI explanation of those deltas, not a new score.
          </p>
          <div className="card" style={{ marginBottom: "1rem" }}>
            <strong>AI explanation (not a decision)</strong>
            <p>{data.explanation.summary}</p>
            {data.explanation.notes.length ? (
              <ul>
                {data.explanation.notes.map((n) => (
                  <li key={n}>{n}</li>
                ))}
              </ul>
            ) : null}
          </div>
          <div className="compare-grid">
            {data.candidates.map((c) => (
              <div className="card" key={c.application_id}>
                <h2 style={{ marginTop: 0 }}>{c.candidate_name}</h2>
                <p>
                  <strong>{c.final_score.toFixed(1)}</strong> · {c.recommendation}
                </p>
                <p className="muted">{c.outcome}</p>
                <dl className="dims">
                  {Object.entries(c.dimensions).map(([k, v]) => (
                    <div key={k}>
                      <dt>{k.replaceAll("_", " ")}</dt>
                      <dd>{v.toFixed(1)}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            ))}
          </div>
          <h2>Dimension spread</h2>
          <table className="table">
            <thead>
              <tr>
                <th>Dimension</th>
                <th>Spread</th>
              </tr>
            </thead>
            <tbody>
              {data.deltas.map((d) => (
                <tr key={d.dimension}>
                  <td>{d.dimension.replaceAll("_", " ")}</td>
                  <td>{d.spread.toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : null}
    </div>
  );
}
