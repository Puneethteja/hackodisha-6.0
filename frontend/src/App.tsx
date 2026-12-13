import { useEffect, useRef } from "react";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { LandingPage } from "./pages/LandingPage";
import { PatientKiosk } from "./pages/PatientKiosk";
import { DoctorLogin, DoctorShell } from "./pages/DoctorShell";
import { DoctorOverview, SessionDirectory, SessionWorkspace, AlertDirectory } from "./pages/DoctorPages";
import { AboutPage } from "./pages/AboutPage";
import { AUTH_CHANNEL_NAME, AUTH_REQUIRED_EVENT, clearAuthToken } from "./lib/api";

export default function App() {
  const navigate = useNavigate();
  const location = useLocation();
  const pathname = useRef(location.pathname);
  pathname.current = location.pathname;

  useEffect(() => {
    function requireSignIn(reason: string) {
      const currentPath = pathname.current;
      if (!currentPath.startsWith("/patient") && !currentPath.startsWith("/doctor")) return;
      const target = currentPath.startsWith("/patient") ? "/patient/login" : "/doctor/login";
      if (currentPath !== target) {
        navigate(target, { replace: true, state: { authReason: reason } });
      }
    }

    function onAuthRequired(event: Event) {
      const detail = (event as CustomEvent<{ reason?: string }>).detail;
      requireSignIn(detail?.reason ?? "expired");
    }

    window.addEventListener(AUTH_REQUIRED_EVENT, onAuthRequired);
    const channel = typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel(AUTH_CHANNEL_NAME);
    if (channel) {
      channel.onmessage = (event: MessageEvent<{ type?: string; reason?: string }>) => {
        if (event.data?.type !== "auth-required") return;
        clearAuthToken();
        requireSignIn(event.data.reason ?? "signed-out");
      };
    }
    return () => {
      window.removeEventListener(AUTH_REQUIRED_EVENT, onAuthRequired);
      channel?.close();
    };
  }, [navigate]);

  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/patient/:step?" element={<PatientKiosk />} />
      <Route path="/doctor/login" element={<DoctorLogin />} />
      <Route path="/doctor" element={<DoctorShell />}>
        <Route index element={<Navigate to="dashboard" replace />} />
        <Route path="dashboard" element={<DoctorOverview />} />
        <Route path="sessions" element={<SessionDirectory />} />
        <Route path="sessions/:sessionId" element={<SessionWorkspace />} />
        <Route path="alerts" element={<AlertDirectory />} />
        <Route path="settings" element={<AboutPage embedded />} />
      </Route>
      <Route path="/about" element={<AboutPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
