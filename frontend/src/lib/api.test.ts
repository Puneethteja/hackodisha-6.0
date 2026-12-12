import { beforeEach, describe, expect, it, vi } from "vitest";
import { api, getApiBase, setAuthToken } from "./api";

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
