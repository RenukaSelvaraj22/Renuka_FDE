import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { User } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { humanize } from "../lib/format";

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [users, setUsers] = useState<User[]>([]);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.demoUsers().then(setUsers).catch(() => setUsers([]));
  }, []);

  async function signIn(e: string, p: string) {
    setError(null);
    try {
      await login(e, p);
      navigate("/");
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <div className="login-page">
      <div className="login-panel">
        <div className="brand brand-lg">
          <span className="brand-mark">N</span>
          <div>
            <strong>NorthSar Contract Hub</strong>
            <small>One accountable journey from request to renewal</small>
          </div>
        </div>
        <form onSubmit={(ev) => { ev.preventDefault(); signIn(email, password); }} className="login-form">
          <label>Email<input value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" /></label>
          <label>Password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" /></label>
          <button className="btn btn-primary" type="submit">Sign in</button>
          {error && <div className="error-box">{error}</div>}
        </form>
      </div>
      {users.length > 0 && (
        <div className="persona-panel">
          <h3>Demo personas</h3>
          <p className="muted">Pick a persona to see the journey from that role. All demo passwords are <code>demo</code>.</p>
          <div className="persona-grid">
            {users.map((u) => (
              <button key={u.id} className="persona" onClick={() => signIn(u.email, "demo")}>
                <strong>{u.full_name}</strong>
                <span>{u.job_title}</span>
                <small>{u.roles.map(humanize).join(" · ")}</small>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
