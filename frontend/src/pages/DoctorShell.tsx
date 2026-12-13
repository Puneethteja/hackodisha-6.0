import { Activity, Bell, ClipboardList, LayoutDashboard, LogOut, Settings, Users } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { AuthForm } from "../components/AuthForm";
import { Brand, DemoNotice } from "../components/ui";
import { useConnectivity } from "../hooks/useConnectivity";
import { api, ApiError, getAuthToken, setAuthToken } from "../lib/api";

const isDemoMode = import.meta.env.DEV && import.meta.env.VITE_DEMO_MODE !== "false";

export function DoctorLogin() {
  const navigate = useNavigate();
  const location = useLocation();
  const authReason = (location.state as { authReason?: string } | null)?.authReason;

  function enterDemo() {
    setAuthToken(null);
    sessionStorage.setItem("signalcare.doctor-demo", "true");
    navigate("/doctor/dashboard");
  }

  return (
    <div className="login-page">
      <header className="simple-topbar"><Brand /><Link className="text-link" to="/">Back to home</Link></header>
      <main className="login-card panel">
        <div className="doctor-login-icon"><Activity size={24} /></div>
        {isDemoMode ? (
          <>
            <span className="eyebrow">CLINICIAN WORKSPACE</span>
            <h1>Welcome back</h1>
            <p>Review patient-confirmed information and coordinate a clearer conversation.</p>
            <DemoNotice />
            <button className="button button--primary button--large button--wide" onClick={enterDemo}>Continue in synthetic demo <Users size={18} /></button>
            <p className="small-note">This local demo uses synthetic information and development role headers. It is not production authentication.</p>
          </>
        ) : (
          <AuthForm
            role="doctor"
            authReason={authReason}
            onAuthenticated={() => navigate("/doctor/dashboard", { replace: true })}
          />
        )}
      </main>
      <footer className="login-footer"><Link to="/about">Prototype limitations and privacy</Link><span>Not validated for clinical use</span></footer>
    </div>
  );
}

export function DoctorShell() {
  const navigate = useNavigate();
  const demo = sessionStorage.getItem("signalcare.doctor-demo") === "true";
  const token = getAuthToken();
  const { online, pending, syncError } = useConnectivity("doctor");
  const [authState, setAuthState] = useState<"checking" | "ready" | "offline" | "forbidden">(
    () => (token && !demo ? "checking" : "ready"),
  );
  const [authAttempt, setAuthAttempt] = useState(0);

  useEffect(() => {
    if (demo || !token) {
      setAuthState("ready");
      return;
    }
    let active = true;
    setAuthState("checking");
    void api.currentUser().then((user) => {
      if (!active) return;
      setAuthState(["doctor", "staff", "admin"].includes(user.role) ? "ready" : "forbidden");
    }).catch((error: unknown) => {
      if (!active) return;
      setAuthState(error instanceof ApiError && error.status === 0 ? "offline" : "forbidden");
    });
    return () => {
      active = false;
    };
  }, [authAttempt, demo, token]);

  if (!demo && !token) return <Navigate to="/doctor/login" replace />;

  function signOut() {
    setAuthToken(null);
    sessionStorage.removeItem("signalcare.doctor-demo");
    navigate("/doctor/login");
  }

  if (authState !== "ready") {
    return (
      <div className="login-page">
        <main className="login-card panel">
          <span className="eyebrow">CLINICIAN WORKSPACE</span>
          <h1>{authState === "checking" ? "Checking your sign-in" : authState === "offline" ? "Cannot verify sign-in" : "Access not permitted"}</h1>
          {authState === "checking" ? (
            <p role="status">Please wait while we validate your account.</p>
          ) : authState === "offline" ? (
            <>
              <p>The backend could not be reached. Your saved sign-in is kept; retry when the connection is available.</p>
              <button className="button button--primary button--wide" onClick={() => setAuthAttempt((attempt) => attempt + 1)}>Retry</button>
            </>
          ) : (
            <p>This account does not have access to the clinician workspace. Sign in with an authorized care-team account.</p>
          )}
          {authState !== "checking" && <button className="button button--quiet button--wide" onClick={signOut}>Sign out</button>}
        </main>
      </div>
    );
  }

  const navigation = [
    { to: "/doctor/dashboard", label: "Overview", icon: LayoutDashboard, end: true },
    { to: "/doctor/sessions", label: "Active sessions", icon: Users },
    { to: "/doctor/alerts", label: "Emergency alerts", icon: Bell },
  ];

  return (
    <div className="doctor-app">
      <aside className="doctor-sidebar">
        <Brand />
        <div className="sidebar-label">WORKSPACE</div>
        <nav aria-label="Doctor navigation" className="doctor-nav">
          {navigation.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => `doctor-nav-link${isActive ? " active" : ""}`}>
              <Icon size={18} /><span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <NavLink to="/doctor/settings" className={({ isActive }) => `doctor-nav-link${isActive ? " active" : ""}`}><Settings size={18} /><span>Prototype information</span></NavLink>
          <div className="sidebar-profile">
            <div className="profile-avatar">DR</div><div><b>Care team</b><small>{demo ? "Synthetic demo" : "Authenticated session"}</small></div>
            <button className="icon-button" aria-label="Sign out" onClick={signOut}><LogOut size={17} /></button>
          </div>
        </div>
      </aside>
      <div className="doctor-main">
        <header className="doctor-topbar">
          <div className="doctor-topbar-title"><ClipboardList size={17} /><span>Clinical communication</span></div>
          <div className="doctor-topbar-right">
            <span className={`doctor-network${online ? " online" : ""}`}><span />{online ? "Backend connected" : "Offline"}{pending > 0 ? ` · ${pending} queued` : ""}</span>
            <span className="profile-avatar profile-avatar--small">DR</span>
          </div>
        </header>
        <DemoNotice small />
        {syncError && <div className="doctor-sync-error" role="alert">{syncError}</div>}
        <main className="doctor-content"><Outlet /></main>
      </div>
      <nav className="doctor-mobile-nav" aria-label="Mobile doctor navigation">
        {navigation.map(({ to, label, icon: Icon, end }) => (
          <NavLink key={to} to={to} end={end} className={({ isActive }) => `doctor-mobile-link${isActive ? " active" : ""}`}><Icon size={18} /><span>{label}</span></NavLink>
        ))}
      </nav>
    </div>
  );
}
