import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  api,
  AUTH_REQUIRED_EVENT,
  getApiBase,
  getAuthToken,
  resolveApiBase,
  setAuthToken,
} from "./api";

describe("API client", () => {
  beforeEach(() => {
    sessionStorage.clear();
  });

  it("sends the selected role and JSON body when creating a session", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: "session-1" }), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await api.createSession("patient");

    const [url, options] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = new Headers(options.headers);
    expect(url).toBe(`${getApiBase()}/sessions`);
    expect(headers.get("X-Role")).toBe("patient");
    expect(headers.get("Content-Type")).toBe("application/json");
    expect(JSON.parse(options.body as string)).toEqual({ consent: false, synthetic: true });
  });

  it("uses a bearer token instead of the development role header", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ sessions: [] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    setAuthToken("test-token");

    await api.listSessions();

    const [, options] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = new Headers(options.headers);
    expect(headers.get("Authorization")).toBe("Bearer test-token");
    expect(headers.has("X-Role")).toBe(false);
  });

  it("uses the credential login endpoint without a role header", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({
        user: { id: "patient-1", username: "patient", role: "patient" },
        accessToken: "issued-token",
        tokenType: "Bearer",
      }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await api.login("patient", "password");

    const [url, options] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = new Headers(options.headers);
    expect(url).toBe(`${getApiBase()}/auth/login`);
    expect(headers.has("X-Role")).toBe(false);
    expect(JSON.parse(options.body as string)).toEqual({ username: "patient", password: "password" });
  });

  it("registers patient accounts with a fixed patient role", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: "patient-1", username: "patient", role: "patient" }), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await api.registerPatient("patient", "password-123", "Patient One");

    const [url, options] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe(`${getApiBase()}/auth/register`);
    expect(JSON.parse(options.body as string)).toEqual({
      username: "patient",
      password: "password-123",
      role: "patient",
      displayName: "Patient One",
    });
  });

  it("clears an invalid bearer token and requests sign-in again on 401", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Invalid or expired token" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      }),
    );
    const authHandler = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    setAuthToken("expired-token");
    window.addEventListener(AUTH_REQUIRED_EVENT, authHandler);

    await expect(api.listSessions()).rejects.toMatchObject({
      name: "ApiError",
      message: "Your sign-in has expired or is missing. Please sign in again.",
      status: 401,
    });

    expect(getAuthToken()).toBeNull();
    expect(authHandler).toHaveBeenCalledOnce();
    window.removeEventListener(AUTH_REQUIRED_EVENT, authHandler);
  });

  it("preserves a token on 403 and translates role errors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "Insufficient role" }), {
          status: 403,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    setAuthToken("valid-token");

    await expect(api.listSessions()).rejects.toMatchObject({
      message: "Your account does not have permission to do that.",
      status: 403,
    });
    expect(getAuthToken()).toBe("valid-token");
  });

  it("preserves a token when the backend is temporarily unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("network unavailable")));
    setAuthToken("still-valid-token");

    await expect(api.listSessions()).rejects.toMatchObject({
      message: "The backend could not be reached. Check the connection and try again.",
      status: 0,
    });
    expect(getAuthToken()).toBe("still-valid-token");
  });

  it("does not default production builds to localhost", () => {
    expect(resolveApiBase(undefined, false)).toBe("");
    expect(resolveApiBase("", true)).toBe("http://localhost:8000");
    expect(resolveApiBase("https://api.signalcare.example/", false)).toBe("https://api.signalcare.example");
  });

  it("preserves structured backend errors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ error: { code: "SESSION_NOT_FOUND", message: "Session not found" } }), {
          status: 404,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );

    await expect(api.getSession("missing", "patient")).rejects.toMatchObject({
      name: "ApiError",
      message: "Session not found",
      status: 404,
      code: "SESSION_NOT_FOUND",
    });
  });
});
