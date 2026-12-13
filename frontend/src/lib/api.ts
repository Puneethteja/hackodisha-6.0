import type {
  CareEvent,
  CareSession,
  ClinicalReport,
  EmergencyAlert,
  InstructionCard,
  UserRole,
} from "../types";

export const AUTH_REQUIRED_EVENT = "signalcare:auth-required";
export const AUTH_CHANNEL_NAME = "signalcare-auth-state";
const TOKEN_KEY = "signalcare.auth-token";
const API_BASE = resolveApiBase(import.meta.env.VITE_API_BASE_URL, import.meta.env.DEV);

export interface AuthUser {
  id: string;
  username: string;
  role: UserRole;
  displayName?: string | null;
}

interface LoginResponse {
  user: AuthUser;
  accessToken: string | null;
  tokenType: string | null;
  expiresAt?: string;
  expiresIn?: number;
}

interface WebSocketTicketResponse {
  ticket: string;
  expiresAt: string;
  expiresIn: number;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function resolveApiBase(configuredBase: string | undefined, isDevelopment: boolean): string {
  const configured = configuredBase?.trim();
  if (configured) return configured.replace(/\/+$/, "");
  return isDevelopment ? "http://localhost:8000" : "";
}

export function getApiBase(): string {
  if (!API_BASE) {
    throw new ApiError(
      "The backend API URL is not configured. Set VITE_API_BASE_URL for this deployment.",
      0,
      "API_CONFIGURATION_MISSING",
    );
  }
  return API_BASE;
}

export function getAuthToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function clearAuthToken(): void {
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem("signalcare.doctor-demo");
}

function notifyAuthRequired(reason: string, broadcast: boolean): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new CustomEvent(AUTH_REQUIRED_EVENT, { detail: { reason } }));
  if (broadcast && typeof BroadcastChannel !== "undefined") {
    const channel = new BroadcastChannel(AUTH_CHANNEL_NAME);
    channel.postMessage({ type: "auth-required", reason });
    channel.close();
  }
}

export function setAuthToken(token: string | null): void {
  if (token) {
    sessionStorage.setItem(TOKEN_KEY, token);
    sessionStorage.removeItem("signalcare.doctor-demo");
    return;
  }
  const hadToken = Boolean(getAuthToken());
  clearAuthToken();
  if (hadToken) notifyAuthRequired("signed-out", true);
}

async function request<T>(
  path: string,
  role: UserRole | null,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const token = getAuthToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  else if (role && import.meta.env.DEV) headers.set("X-Role", role);

  const url = `${getApiBase()}${path}`;
  let response: Response;
  try {
    response = await fetch(url, { ...init, headers });
  } catch {
    throw new ApiError("The backend could not be reached. Check the connection and try again.", 0);
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code: string | undefined;
    try {
      const body = await response.json() as { detail?: unknown; error?: { message?: string; code?: string } };
      if (typeof body.error?.message === "string") message = body.error.message;
      else if (typeof body.detail === "string") message = body.detail;
      code = body.error?.code;
    } catch {
      // Keep the useful HTTP status message when the server does not return JSON.
    }
    if (response.status === 401 && path !== "/auth/login" && path !== "/auth/register") {
      clearAuthToken();
      notifyAuthRequired(token ? "expired" : "login-required", Boolean(token));
      if (message === "Invalid or expired token" || message === "Bearer authentication required") {
        message = "Your sign-in has expired or is missing. Please sign in again.";
      }
    } else if (response.status === 403 && message === "Insufficient role") {
      message = "Your account does not have permission to do that.";
    }
    throw new ApiError(message, response.status, code);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

const json = (body: unknown): string => JSON.stringify(body);

export const api = {
  health: () => request<{ status: string; database: string; environment: string }>("/health", "staff"),
  login: (username: string, password: string) =>
    request<LoginResponse>("/auth/login", null, {
      method: "POST",
      body: json({ username, password }),
    }),
  registerPatient: (username: string, password: string, displayName?: string) =>
    request<AuthUser>("/auth/register", null, {
      method: "POST",
      body: json({ username, password, role: "patient", displayName }),
    }),
  currentUser: () =>
    request<{ role: UserRole; subject: string }>("/auth/me", null),
  createWebSocketTicket: (sessionId: string) =>
    request<WebSocketTicketResponse>("/auth/ws-ticket", null, {
      method: "POST",
      body: json({ sessionId }),
    }),
  createSession: (role: UserRole, consent = false) =>
    request<CareSession>("/sessions", role, {
      method: "POST",
      body: json({ consent, synthetic: true }),
    }),
  setConsent: (sessionId: string, granted: boolean, role: UserRole = "patient") =>
    request<CareSession>(`/sessions/${encodeURIComponent(sessionId)}/consent`, role, {
      method: "POST",
      body: json({ granted, scope: "clinical-intake" }),
    }),
  getSession: (sessionId: string, role: UserRole) =>
    request<CareSession>(`/sessions/${encodeURIComponent(sessionId)}`, role),
  listSessions: (role: UserRole = "doctor") =>
    request<{ sessions: CareSession[] }>("/sessions?limit=100", role),
  listSlots: (sessionId: string, role: UserRole) =>
    request<{ sessionId: string; slots: Array<import("../types").ClinicalSlot> }>(
      `/sessions/${encodeURIComponent(sessionId)}/slots`,
      role,
    ),
  listEvents: (sessionId: string, role: UserRole) =>
    request<{ sessionId: string; events: CareEvent[] }>(
      `/sessions/${encodeURIComponent(sessionId)}/events`,
      role,
    ),
  postEvent: (event: CareEvent, role: UserRole) =>
    request<{ accepted: boolean; duplicate?: boolean; event: CareEvent }>(
      `/sessions/${encodeURIComponent(event.sessionId)}/events`,
      role,
      { method: "POST", body: json(event) },
    ),
  getReport: (sessionId: string, role: UserRole = "doctor") =>
    request<ClinicalReport>(`/sessions/${encodeURIComponent(sessionId)}/report`, role),
  generateReport: (sessionId: string) =>
    request<ClinicalReport>(`/sessions/${encodeURIComponent(sessionId)}/report`, "doctor", {
      method: "POST",
    }),
  reviewReport: (sessionId: string) =>
    request<ClinicalReport>(`/sessions/${encodeURIComponent(sessionId)}/report/review`, "doctor", {
      method: "POST",
      body: json({ status: "reviewed" }),
    }),
  getAlerts: (sessionId: string) =>
    request<{ sessionId: string; alerts: EmergencyAlert[] }>(
      `/sessions/${encodeURIComponent(sessionId)}/alerts`,
      "doctor",
    ),
  evaluateRules: (sessionId: string, role: UserRole = "patient") =>
    request<{ matched: { fired: string[]; level: string } }>(
      `/sessions/${encodeURIComponent(sessionId)}/rules/evaluate`,
      role,
      { method: "POST" },
    ),
  draftInstructions: (sessionId: string, transcript: string, provider: "rules" | "llm") =>
    request<{ cards: InstructionCard[]; validated: boolean; verify_manually: boolean }>(
      `/sessions/${encodeURIComponent(sessionId)}/instructions/draft`,
      "doctor",
      { method: "POST", body: json({ provider, transcript }) },
    ),
  listInstructions: (sessionId: string, role: UserRole) =>
    request<{ sessionId: string; cards: InstructionCard[] }>(
      `/sessions/${encodeURIComponent(sessionId)}/instructions`,
      role,
    ),
  approveInstruction: (sessionId: string, cardId: string) =>
    request<InstructionCard>(
      `/sessions/${encodeURIComponent(sessionId)}/instructions/approve`,
      "doctor",
      { method: "POST", body: json({ cardId }) },
    ),
  acknowledgeInstruction: (sessionId: string, cardId: string, status: "understood" | "repeat") =>
    request<InstructionCard>(
      `/sessions/${encodeURIComponent(sessionId)}/instructions/${encodeURIComponent(cardId)}/ack`,
      "patient",
      { method: "POST", body: json({ status }) },
    ),
  providerStatus: () =>
    request<{
      gnani: { configured: boolean; realIntegrationTested: boolean };
      featherless: { configured: boolean; realIntegrationTested: boolean };
      adaption: { configured: boolean };
    }>("/providers/status", "doctor"),
};
