import { FormEvent, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Application, InterviewOut, applications, interviews } from "../api";

export default function RecruiterInterview() {
  const { appId } = useParams();
  const [app, setApp] = useState<Application | null>(null);
  const [iv, setIv] = useState<InterviewOut | null>(null);
  const [action, setAction] = useState("confirm");
  const [reason, setReason] = useState("");
  const [notes, setNotes] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function load(id: string) {
    setApp(await applications.get(id));
    try {
      setIv(await interviews.get(id));
    } catch {
      setIv(null);
    }
  }

  useEffect(() => {
    if (!appId) return;
    load(appId).catch((ex) => setErr(ex instanceof Error ? ex.message : "Failed to load"));
  }, [appId]);

  async function approve() {
    if (!appId) return;
    setBusy(true);
    setErr("");
    try {
      setIv(await interviews.approvePlan(appId));
      await load(appId);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Approve failed");
    } finally {
      setBusy(false);
    }
  }

  async function onReview(e: FormEvent) {
    e.preventDefault();
    if (!appId) return;
    setBusy(true);
    setErr("");
    try {
      const body: { action: string; notes?: string; override_reason?: string } = { action, notes };
      if (action === "override_advance") body.override_reason = reason;
      setIv(await interviews.reviewerDecision(appId, body));
      await load(appId);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Review failed");
    } finally {
      setBusy(false);
    }
  }

  async function finalHire(kind: "hire" | "reject") {
    if (!appId) return;
    setBusy(true);
    setErr("");
    try {
      await applications.decide(appId, { action: kind, notes });
      await load(appId);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Decision failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="shell wide">
      <p>
        <Link to={appId ? `/applications/${appId}` : "/jobs"}>← Application</Link>
      </p>
      <h1>Interview</h1>
      {app ? (
        <p className="muted">
          {app.status} · pending {app.pending_action || "none"}
        </p>
      ) : null}
      {err ? <p className="err">{err}</p> : null}
      {iv ? (
        <>
          <div className="card">
            <p className="badge">AI plan (not a decision)</p>
            <p>{iv.plan.summary}</p>
            <ul>
              {(iv.plan.rounds || []).map((r) => (
                <li key={r.round_no}>
                  Round {r.round_no}: {r.focus}
                </li>
              ))}
            </ul>
            {app?.pending_action === "approve_plan" ? (
              <button type="button" disabled={busy} onClick={approve}>
                {busy ? "Generating questions…" : "Approve plan"}
              </button>
            ) : null}
          </div>
          <div className="card" style={{ marginTop: "1rem" }}>
            <h2>Questions and answers</h2>
            {iv.questions.length === 0 ? (
              <p className="muted">Approve the plan to generate questions.</p>
            ) : (
              <ul>
                {iv.questions.map((q) => (
                  <li key={q.id}>
                    <strong>R{q.round_no}:</strong> {q.text}
                    <div className="muted">{q.answer_text || "No answer yet"}</div>
                  </li>
                ))}
              </ul>
            )}
          </div>
          {iv.final_score != null ? (
            <div className="split" style={{ marginTop: "1rem" }}>
              <section className="card panel-ai">
                <p className="badge">AI interview eval (not a decision)</p>
                <p>
                  Score <strong>{iv.final_score.toFixed(1)}</strong>
                </p>
              </section>
              <section className="card panel-human">
                {app?.pending_action === "interviewer_review" ? (
                  <form className="stack" onSubmit={onReview}>
                    <label>
                      Action
                      <select value={action} onChange={(e) => setAction(e.target.value)}>
                        <option value="confirm">Confirm AI outcome</option>
                        <option value="reject">Recommend reject</option>
                        <option value="override_advance">Override to final review</option>
                      </select>
                    </label>
                    <label>
                      Notes
                      <textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} />
                    </label>
                    {action === "override_advance" ? (
                      <label>
                        Override reason
                        <input value={reason} onChange={(e) => setReason(e.target.value)} required />
                      </label>
                    ) : null}
                    <button type="submit" disabled={busy}>
                      Submit interviewer review
                    </button>
                  </form>
                ) : app?.pending_action === "final_decision" ? (
                  <div className="row">
                    <button type="button" disabled={busy} onClick={() => finalHire("hire")}>
                      Hire
                    </button>
                    <button
                      className="secondary"
                      type="button"
                      disabled={busy}
                      onClick={() => finalHire("reject")}
                    >
                      Reject
                    </button>
                  </div>
                ) : (
                  <p className="muted">No interviewer action pending.</p>
                )}
              </section>
            </div>
          ) : null}
        </>
      ) : (
        <p className="muted">Advance the candidate from the evaluation page to start an interview.</p>
      )}
    </div>
  );
}
