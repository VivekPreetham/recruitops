import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { jobs } from "../api";

export default function JobNew() {
  const nav = useNavigate();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [err, setErr] = useState("");

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr("");
    try {
      const job = await jobs.create(title, description);
      nav(`/jobs/${job.id}`);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Could not create job");
    }
  }

  return (
    <div className="shell">
      <p>
        <Link to="/jobs">← Jobs</Link>
      </p>
      <h1>New job</h1>
      <form className="card stack" onSubmit={onSubmit}>
        <label>
          Title
          <input value={title} onChange={(e) => setTitle(e.target.value)} required minLength={2} />
        </label>
        <label>
          Description
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            required
            minLength={10}
            rows={8}
          />
        </label>
        {err ? <p className="err">{err}</p> : null}
        <button type="submit">Create</button>
      </form>
    </div>
  );
}
