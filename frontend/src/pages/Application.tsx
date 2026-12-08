import { FormEvent, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Application,
  DecisionOut,
  Evaluation,
  SseEvent,
  applications,
  readWorkflowStream,
} from "../api";

export default function ApplicationPage() {
  const { appId } = useParams();
  const [app, setApp] = useState<Application | null>(null);
  const [ev, setEv] = useState<Evaluation | null>(null);
  const [events, setEvents] = useState<SseEvent[]>([]);
  const [decision, setDecision] = useState<DecisionOut | null>(null);
  const [action, setAction] = useState("advance");
  const [notes, setNotes] = useState("");
  const [override, setOverride] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function refresh(id: string) {
    const row = await applications.get(id);
    setApp(row);
    try {
      setEv(await applications.evaluation(id));
    } catch {
      setEv(null);
    }
    try {
      setEvents(await readWorkflowStream(id));
    } catch {
      setEvents([]);
    }
  }

  useEffect(() => {
    if (!appId) return;
    refresh(appId).catch((ex) => setErr(ex instanceof Error ? ex.message : "Failed to load"));
  }, [appId]);

  async function runEvaluate() {
    if (!appId) return;
    setBusy(true);
    setErr("");
    try {
      setEv(await applications.evaluate(appId));
      await refresh(appId);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Evaluate failed");
    } finally {
      setBusy(false);
    }
  }

  async function onDecide(e: FormEvent) {
    e.preventDefault();
    if (!appId) return;
    setBusy(true);
    setErr("");
    try {
      const body: { action: string; notes?: string; override_reason?: string } = { action, notes };
      if (action === "override_advance") body.override_reason = override;
      setDecision(await applications.decide(appId, body));
      await refresh(appId);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Decision failed");
    } finally {
      setBusy(false);
    }
  }

  if (!app && !err) return <div className="shell muted">Loading…</div>;

  const waiting = app?.pending_action === "recruiter_decision";
  const dims = ev?.score_breakdown?.dimensions || {};

  return (
    <div className="shell wide">
      <p>
        {app ? <Link to={`/jobs/${app.job_id}/rankings`}>← Rankings</Link> : <Link to="/jobs">← Jobs</Link>}
      </p>
      <h1>Application</h1>
      {app ? (
        <p className="muted">
          Status <span className="badge">{app.status}</span> · stage {app.current_stage}
          {app.pending_action ? ` · pending ${app.pending_action}` : ""}
        </p>
      ) : null}
      {err ? <p className="err">{err}</p> : null}

      <div className="card" style={{ marginBottom: "1rem" }}>
        <strong>Progress</strong>
        {events.length === 0 ? (
          <p className="muted">No workflow events yet. Run evaluation to fill the checklist.</p>
        ) : (
          <ol className="checklist">
            {events.map((e, i) => (
              <li key={`${e.event}-${i}`}>
                <span className="badge">{e.event}</span>{" "}
                {typeof e.data.node === "string"
                  ? e.data.node
                  : typeof e.data.pending_action === "string"
                    ? String(e.data.pending_action)
                    : typeof e.data.stage === "string"
                      ? String(e.data.stage)
                      : JSON.stringify(e.data)}
              </li>
            ))}
          </ol>
        )}
      </div>

      {!ev ? (
        <p>
          <button type="button" disabled={busy} onClick={runEvaluate}>
            {busy ? "Evaluating…" : "Run AI evaluation"}
          </button>
        </p>
      ) : (
        <div className="split">
          <section className="card panel-ai">
            <p className="badge">AI recommendation (not a decision)</p>
            <h2 style={{ marginTop: 0 }}>{ev.recommendation}</h2>
            <p>
              Score <strong>{ev.final_score.toFixed(1)}</strong> · outcome {ev.outcome}
            </p>
            {ev.model ? <p className="muted">Model {ev.model}</p> : null}
            <h3>Breakdown</h3>
            <dl className="dims">
              {Object.entries(dims).map(([k, v]) => (
                <div key={k}>
                  <dt>{k.replaceAll("_", " ")}</dt>
                  <dd>{Number(v).toFixed(1)}</dd>
                </div>
              ))}
            </dl>
            <h3>Evidence</h3>
            {ev.evidence.length === 0 ? (
              <p className="muted">No evidence rows.</p>
            ) : (
              <ul>
                {ev.evidence.slice(0, 12).map((item, i) => (
                  <li key={i}>
                    <strong>{item.dimension}:</strong> {item.claim}
                    {item.evidence_text ? ` — ${item.evidence_text}` : ""}
                  </li>
                ))}
              </ul>
            )}
          </section>
          <section className="card panel-human">
            <p className="badge">Recruiter decision</p>
            {waiting ? (
              <form className="stack" onSubmit={onDecide}>
                <label>
                  Action
                  <select value={action} onChange={(e) => setAction(e.target.value)}>
                    <option value="advance">Advance</option>
                    <option value="reject">Reject</option>
                    <option value="override_advance">Override advance</option>
                  </select>
                </label>
                <label>
                  Notes
                  <textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={3} />
                </label>
                {action === "override_advance" ? (
                  <label>
                    Override reason (required)
                    <input value={override} onChange={(e) => setOverride(e.target.value)} required />
                  </label>
                ) : null}
                <button type="submit" disabled={busy}>
                  {busy ? "Saving…" : "Submit decision"}
                </button>
              </form>
            ) : (
              <p>
                {decision
                  ? `Recorded ${decision.action} → ${decision.final_status}`
                  : app?.status === "hired" || app?.status === "rejected"
                    ? `Closed: ${app.current_stage} / ${app.status}`
                    : app?.pending_action
                      ? `Next: ${app.pending_action}`
                      : "No pending recruiter action."}
              </p>
            )}
            {app?.pending_action && app.pending_action !== "recruiter_decision" ? (
              <p>
                <Link to={`/applications/${app.id}/interview`}>Open interview</Link>
              </p>
            ) : null}
          </section>
        </div>
      )}
    </div>
  );
}
