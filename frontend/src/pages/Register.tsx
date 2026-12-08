import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { auth, setToken } from "../api";

export default function Register() {
  const nav = useNavigate();
  const [full_name, setName] = useState("");
  const [organization_name, setOrg] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr("");
    try {
      await auth.registerRecruiter({ email, password, full_name, organization_name });
      const tok = await auth.login(email, password);
      setToken(tok.access_token);
      nav("/jobs");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Register failed");
    }
  }

  return (
    <div className="shell">
      <h1>Create recruiter account</h1>
      <form className="card stack" onSubmit={onSubmit} style={{ maxWidth: 420 }}>
        <label>
          Your name
          <input value={full_name} onChange={(e) => setName(e.target.value)} required />
        </label>
        <label>
          Organization
          <input value={organization_name} onChange={(e) => setOrg(e.target.value)} required minLength={2} />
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
          Already have an account? <Link to="/login">Sign in</Link>
          {" · "}
          <Link to="/register/candidate">I am a candidate</Link>
        </p>
      </form>
    </div>
  );
}
