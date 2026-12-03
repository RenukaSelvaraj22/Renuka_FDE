import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { humanize } from "../lib/format";

export default function Layout() {
  const { user, logout, hasRole } = useAuth();
  const navigate = useNavigate();

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">N</span>
          <div>
            <strong>NorthSar</strong>
            <small>Contract Hub</small>
          </div>
        </div>
        <nav>
          <NavLink to="/" end>Home</NavLink>
          <NavLink to="/due-soon">Due soon</NavLink>
          <NavLink to="/awaiting-action">Awaiting action</NavLink>
          <NavLink to="/at-risk">At risk</NavLink>
          <NavLink to="/contracts">All contracts</NavLink>
          <NavLink to="/workflows">Workflows</NavLink>
          {hasRole("BUSINESS_OWNER") && <NavLink to="/new-request">New contract request</NavLink>}
        </nav>
        <div className="sidebar-user">
          <div className="avatar">{user?.full_name.split(" ").map((p) => p[0]).join("")}</div>
          <div>
            <strong>{user?.full_name}</strong>
            <small>{user?.roles.map(humanize).join(" · ")}</small>
          </div>
          <button className="link" onClick={() => { logout(); navigate("/login"); }}>Switch user</button>
        </div>
      </aside>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
