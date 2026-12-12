import { Navigate, Route, Routes } from "react-router-dom";
import { LandingPage } from "./pages/LandingPage";
import { PatientKiosk } from "./pages/PatientKiosk";
import { DoctorLogin, DoctorShell } from "./pages/DoctorShell";
import { DoctorOverview, SessionDirectory, SessionWorkspace, AlertDirectory } from "./pages/DoctorPages";
import { AboutPage } from "./pages/AboutPage";

export default function App() {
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
