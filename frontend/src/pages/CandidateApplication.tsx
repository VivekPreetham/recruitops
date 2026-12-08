import { FormEvent, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Application, InterviewOut, applications, interviews } from "../api";

export default function CandidateApplication() {
  const { appId } = useParams();
  const [app, setApp] = useState<Application | null>(null);
  const [iv, setIv] = useState<InterviewOut | null>(null);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function load(id: string) {
    setApp(await applications.get(id));
    try {
      const row = await interviews.get(id);
      setIv(row);
      const next: Record<string, string> = {};
      for (const q of row.questions) next[q.id] = q.answer_text || "";
      setDrafts(next);
    } catch {
      setIv(null);
    }
  }

  useEffect(() => {
    if (!appId) return;
    load(appId).catch((ex) => setErr(ex instanceof Error ? ex.message : "Failed to load"));
  }, [appId]);

  async function onAnswers(e: FormEvent) {
    e.preventDefault();
    if (!appId || !iv) return;
    setBusy(true);
    setErr("");
    try {
      const answers = iv.questions.map((q) => ({
        question_id: q.id,
        answer_text: drafts[q.id] || "",
      }));
      setIv(await interviews.submitAnswers(appId, answers));
      if (appId) await load(appId);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Submit failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="shell">
      <p>
        <Link to="/portal">← Portal</Link>
      </p>
      <h1>Application</h1>
      {app ? (
        <p className="muted">
          Status <span className="badge">{app.status}</span> · {app.current_stage}
          {app.pending_action ? ` · pending ${app.pending_action}` : ""}
        </p>
      ) : null}
      {err ? <p className="err">{err}</p> : null}
      {app?.pending_action === "await_answers" && iv ? (
        <form className="stack" onSubmit={onAnswers}>
          {iv.questions.map((q) => (
            <label key={q.id}>
              Round {q.round_no}: {q.text}
              <textarea
                rows={4}
                value={drafts[q.id] || ""}
                onChange={(e) => setDrafts({ ...drafts, [q.id]: e.target.value })}
                required
              />
            </label>
          ))}
          <button type="submit" disabled={busy}>
            {busy ? "Sending…" : "Submit answers"}
          </button>
        </form>
      ) : iv ? (
        <div className="card">
          <p className="muted">Interview status {iv.status}. Waiting on the recruiter if answers are in.</p>
          <ul>
            {iv.questions.map((q) => (
              <li key={q.id}>
                <strong>R{q.round_no}:</strong> {q.text}
                {q.answer_text ? <div className="muted">{q.answer_text}</div> : null}
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p className="muted">No interview yet. After a recruiter advances you, questions appear here.</p>
      )}
    </div>
  );
}
