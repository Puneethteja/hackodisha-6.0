import { useState, type FormEvent } from "react";
import { ArrowRight } from "lucide-react";
import { api, ApiError, setAuthToken } from "../lib/api";

type AuthFormProps = {
  role: "patient" | "doctor";
  authReason?: string;
  onAuthenticated: () => void;
};

const authReasonText: Record<string, string> = {
  expired: "Your sign-in expired. Please sign in again.",
  "login-required": "Sign in to continue.",
  "signed-out": "You have signed out.",
};

export function AuthForm({ role, authReason, onAuthenticated }: AuthFormProps) {
  const [registering, setRegistering] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const isPatient = role === "patient";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      if (registering) {
        await api.registerPatient(username.trim(), password, displayName.trim() || undefined);
      }
      const result = await api.login(username.trim(), password);
      if (!result.accessToken) {
        throw new ApiError(
          "Authentication is not configured on this server. Please contact the care team.",
          503,
          "AUTHENTICATION_UNAVAILABLE",
        );
      }
      const permitted = isPatient
        ? result.user.role === "patient"
        : ["doctor", "staff", "admin"].includes(result.user.role);
      if (!permitted) {
        throw new ApiError(
          isPatient
            ? "This account cannot access the patient kiosk. Sign in with a patient account."
            : "This account cannot access the clinician workspace.",
          403,
          "ROLE_NOT_PERMITTED",
        );
      }
      setAuthToken(result.accessToken);
      setPassword("");
      onAuthenticated();
    } catch (authError) {
      setError(authError instanceof Error ? authError.message : "Could not sign in. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  function toggleRegistration() {
    setRegistering((current) => !current);
    setError("");
  }

  return (
    <>
      <span className="eyebrow">{isPatient ? "PATIENT ACCESS" : "CLINICIAN WORKSPACE"}</span>
      <h1>{registering ? "Create a patient account" : isPatient ? "Sign in to continue" : "Welcome back"}</h1>
      <p>
        {isPatient
          ? "Use your patient account before sharing information with your care team."
          : "Sign in with your care-team account to review patient-confirmed information."}
      </p>
      {authReason && authReasonText[authReason] && <p className="small-note" role="status">{authReasonText[authReason]}</p>}
      <form onSubmit={(event) => void submit(event)}>
        {registering && (
          <label className="field-label" htmlFor={`${role}-display-name`}>
            Name (optional)
            <input
              id={`${role}-display-name`}
              className="text-input"
              autoComplete="name"
              maxLength={120}
              value={displayName}
              onChange={(event) => setDisplayName(event.target.value)}
            />
          </label>
        )}
        <label className="field-label" htmlFor={`${role}-username`}>
          Username
          <input
            id={`${role}-username`}
            className="text-input"
            autoComplete="username"
            minLength={registering ? 3 : 1}
            maxLength={64}
            required
            value={username}
            onChange={(event) => setUsername(event.target.value)}
          />
        </label>
        <label className="field-label" htmlFor={`${role}-password`}>
          Password
          <input
            id={`${role}-password`}
            className="text-input"
            type="password"
            autoComplete={registering ? "new-password" : "current-password"}
            minLength={registering ? 8 : 1}
            maxLength={128}
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        {error && <div className="form-error" role="alert">{error}</div>}
        <button className="button button--primary button--large button--wide" type="submit" disabled={loading}>
          {loading ? "Signing in..." : registering ? "Create account" : "Sign in"} <ArrowRight size={18} />
        </button>
      </form>
      {isPatient ? (
        <button className="button button--quiet button--wide" type="button" onClick={toggleRegistration} disabled={loading}>
          {registering ? "Already have an account? Sign in" : "New patient? Create an account"}
        </button>
      ) : (
        <p className="small-note">Clinician accounts must be provisioned by an authorized administrator.</p>
      )}
    </>
  );
}
