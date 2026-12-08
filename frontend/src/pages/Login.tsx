import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { auth, homePath, setToken } from "../api";

export default function Login() {
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr("");
    try {
      const tok = await auth.login(email, password);
      setToken(tok.access_token);
      const me = await auth.me();
      nav(homePath(me.role));
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Login failed");
    }
  }

  return (
    <div className="shell">
      <h1>RecruitOps</h1>
      <p className="muted">Sign in</p>
      <form className="card stack" onSubmit={onSubmit} style={{ maxWidth: 420 }}>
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
        <button type="submit">Sign in</button>
        <p className="muted">
          New org? <Link to="/register">Register as recruiter</Link>
          {" · "}
          <Link to="/register/candidate">Candidate</Link>
        </p>
      </form>
    </div>
  );
}
