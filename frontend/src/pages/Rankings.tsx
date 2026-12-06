import { FormEvent, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Job, RankingRow, jobs } from "../api";

export default function Rankings() {
  const { id } = useParams();
  const nav = useNavigate();
  const [job, setJob] = useState<Job | null>(null);
  const [items, setItems] = useState<RankingRow[]>([]);
  const [total, setTotal] = useState(0);
  const [sort, setSort] = useState("score_desc");
  const [minScore, setMinScore] = useState("");
  const [skill, setSkill] = useState("");
  const [picked, setPicked] = useState<string[]>([]);
  const [err, setErr] = useState("");

  function load(next = { sort, min_score: minScore, skill }) {
    if (!id) return;
    jobs
      .rankings(id, {
        sort: next.sort,
        min_score: next.min_score || undefined,
        skill: next.skill || undefined,
      })
      .then((p) => {
        setItems(p.items);
        setTotal(p.total);
      })
      .catch((ex) => setErr(ex instanceof Error ? ex.message : "Failed to load rankings"));
  }

  useEffect(() => {
    if (!id) return;
    jobs.get(id).then(setJob).catch((ex) => setErr(ex instanceof Error ? ex.message : "Not found"));
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  function onFilter(e: FormEvent) {
    e.preventDefault();
    setErr("");
    load();
  }

  function toggle(appId: string) {
    setPicked((cur) => {
      if (cur.includes(appId)) return cur.filter((x) => x !== appId);
      if (cur.length >= 5) return cur;
      return [...cur, appId];
    });
  }

  function goCompare() {
    if (!id || picked.length < 2) return;
    nav(`/jobs/${id}/compare?ids=${picked.join(",")}`);
  }

  return (
    <div className="shell">
      <p>
        <Link to={`/jobs/${id}`}>← {job?.title ?? "Job"}</Link>
      </p>
      <div className="row">
        <h1 style={{ margin: 0 }}>Rankings</h1>
        <span className="muted">{total} evaluated</span>
      </div>
      <form className="card row" onSubmit={onFilter} style={{ margin: "1rem 0" }}>
        <label>
          Sort
          <select value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="score_desc">Score high → low</option>
            <option value="score_asc">Score low → high</option>
            <option value="created_at">Newest application</option>
          </select>
        </label>
        <label>
          Min score
          <input
            value={minScore}
            onChange={(e) => setMinScore(e.target.value)}
            type="number"
            min={0}
            max={100}
            placeholder="e.g. 70"
          />
        </label>
        <label>
          Skill
          <input value={skill} onChange={(e) => setSkill(e.target.value)} placeholder="Docker" />
        </label>
        <button type="submit">Apply</button>
      </form>
      {err ? <p className="err">{err}</p> : null}
      <p className="muted">Select 2–5 people, then compare. Scores come from code, not the LLM.</p>
      {items.length === 0 ? (
        <p className="muted">No evaluated applicants yet.</p>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th />
              <th>Candidate</th>
              <th>Score</th>
              <th>AI label</th>
              <th>Outcome</th>
            </tr>
          </thead>
          <tbody>
            {items.map((row) => (
              <tr key={row.application_id}>
                <td>
                  <input
                    type="checkbox"
                    checked={picked.includes(row.application_id)}
                    onChange={() => toggle(row.application_id)}
                  />
                </td>
                <td>
                  <Link to={`/applications/${row.application_id}`}>{row.candidate_name}</Link>
                </td>
                <td>{row.final_score.toFixed(1)}</td>
                <td>{row.recommendation}</td>
                <td>{row.outcome}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p>
        <button type="button" disabled={picked.length < 2} onClick={goCompare}>
          Compare selected ({picked.length})
        </button>
      </p>
    </div>
  );
}
