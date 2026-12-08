import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { auth, homePath, setToken } from "../api";

export default function RegisterCandidate() {
  const nav = useNavigate();
  const [full_name, setName] = useState("");
  const [org_slug, setSlug] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr("");
    try {
      await auth.registerCandidate({ email, password, full_name, org_slug });
      const tok = await auth.login(email, password);
      setToken(tok.access_token);
      nav(homePath("candidate"));
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Register failed");
    }
  }

  return (
    <div className="shell">
      <h1>Create candidate account</h1>
      <form className="card stack" onSubmit={onSubmit} style={{ maxWidth: 420 }}>
        <label>
          Your name
          <input value={full_name} onChange={(e) => setName(e.target.value)} required />
        </label>
        <label>
          Organization slug
          <input
            value={org_slug}
            onChange={(e) => setSlug(e.target.value)}
            required
            minLength={2}
            placeholder="acme"
          />
        </label>
        <label>
          Email
          <input value={email} onChange={(e) => setEmail(e.target.value)} type="email" required />
        </label>
        <label>
          Password
          <input
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            type="password"
            required
            minLength={8}
          />
        </label>
        {err ? <p className="err">{err}</p> : null}
        <button type="submit">Register</button>
        <p className="muted">
          Recruiter? <Link to="/register">Create an organization</Link>
        </p>
      </form>
    </div>
  );
}
