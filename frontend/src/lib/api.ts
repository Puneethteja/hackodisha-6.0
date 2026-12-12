import type {
  CareEvent,
  CareSession,
  ClinicalReport,
  EmergencyAlert,
  InstructionCard,
  UserRole,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(/\/+$/, "");
const TOKEN_KEY = "signalcare.auth-token";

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

export function getApiBase(): string {
  return API_BASE;
}

export function getAuthToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setAuthToken(token: string | null): void {
  if (token) sessionStorage.setItem(TOKEN_KEY, token);
  else sessionStorage.removeItem(TOKEN_KEY);
}

async function request<T>(
  path: string,
  role: UserRole,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const token = getAuthToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  else headers.set("X-Role", role);

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, headers });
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
    throw new ApiError(message, response.status, code);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

const json = (body: unknown): string => JSON.stringify(body);

export const api = {
  health: () => request<{ status: string; database: string; environment: string }>("/health", "staff"),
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
