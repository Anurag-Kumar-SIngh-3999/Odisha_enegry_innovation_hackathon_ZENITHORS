import { afterEach, describe, expect, it, vi } from "vitest";
import { apiGet, apiPost, apiUpload } from "./api";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("API client", () => {
  it("returns decoded JSON for successful requests", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ status: "ok" }), { status: 200 }),
    ));

    await expect(apiGet<{ status: string }>("/health")).resolves.toEqual({ status: "ok" });
  });

  it("uses the API detail message for failed responses", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Import a CSV first." }), { status: 409 }),
    ));

    await expect(apiGet("/api/v1/anomalies")).rejects.toThrow("Import a CSV first.");
  });

  it("sends uploaded files as multipart form data without setting content type", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    const file = new File(["meter_id"], "readings.csv", { type: "text/csv" });

    await apiUpload("/api/v1/uploads", file, { is_synthetic_demo: "true" });

    const [, options] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(options.body).toBeInstanceOf(FormData);
    expect(new Headers(options.headers).has("Content-Type")).toBe(false);
    expect(options.credentials).toBe("include");
  });

  it("includes cookies on read requests", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ status: "ok" }), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await apiGet("/api/v1/auth/me");

    expect(fetchMock.mock.calls[0][1]).toMatchObject({ credentials: "include" });
  });

  it("adds the readable CSRF cookie to state-changing request headers", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("document", { cookie: "gridwise_csrf=csrf-token" });

    await apiPost("/api/v1/meters", {});

    expect(new Headers(fetchMock.mock.calls[0][1].headers).get("X-CSRF-Token")).toBe("csrf-token");
  });
});
