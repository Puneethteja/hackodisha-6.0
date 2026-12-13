import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthForm } from "./AuthForm";
import { getAuthToken } from "../lib/api";

describe("AuthForm", () => {
  beforeEach(() => {
    sessionStorage.clear();
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("stores the authenticated patient token after successful login", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({
        user: { id: "patient-1", username: "patient", role: "patient" },
        accessToken: "patient-token",
        tokenType: "Bearer",
      }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    const onAuthenticated = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<AuthForm role="patient" onAuthenticated={onAuthenticated} />);

    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "patient" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "test-password" } });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => expect(onAuthenticated).toHaveBeenCalledOnce());
    expect(getAuthToken()).toBe("patient-token");
  });

  it("rejects a patient account from the clinician workspace", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({
        user: { id: "patient-1", username: "patient", role: "patient" },
        accessToken: "patient-token",
        tokenType: "Bearer",
      }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    const onAuthenticated = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<AuthForm role="doctor" onAuthenticated={onAuthenticated} />);

    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "patient" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "test-password" } });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This account cannot access the clinician workspace.",
    );
    expect(onAuthenticated).not.toHaveBeenCalled();
    expect(getAuthToken()).toBeNull();
  });
});
