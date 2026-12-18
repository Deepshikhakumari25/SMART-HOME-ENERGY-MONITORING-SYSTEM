import { describe, expect, it, vi, beforeEach } from "vitest";
import { api, ApiError } from "./client";

const mockFetch = vi.fn();
vi.stubGlobal("fetch", mockFetch);

function jsonResponse(body: unknown, status = 200) {
  // return a NEW Response each call - bodies are single-use
  return () =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      }),
    );
}

beforeEach(() => mockFetch.mockReset());

describe("api client", () => {
  it("fetches health", async () => {
    mockFetch.mockImplementation(jsonResponse({ status: "ok" }));
    const r = await api.health();
    expect(r.status).toBe("ok");
    expect(mockFetch).toHaveBeenCalledWith("/health", expect.anything());
  });

  it("encodes device_id in query params", async () => {
    mockFetch.mockImplementation(jsonResponse({ reading: null }));
    await api.latest("dev 1/x");
    const url = mockFetch.mock.calls[0][0] as string;
    expect(url).toContain("device_id=dev%201%2Fx");
  });

  it("throws ApiError with detail on non-2xx", async () => {
    mockFetch.mockImplementation(
      jsonResponse({ detail: "no readings stored yet" }, 404),
    );
    await expect(api.devices()).rejects.toMatchObject({
      name: "ApiError",
      status: 404,
    });
    try {
      await api.devices();
    } catch (e) {
      expect(e).toBeInstanceOf(ApiError);
      expect((e as ApiError).message).toContain("no readings");
    }
  });

  it("returns forecast insufficient_data shape untouched", async () => {
    const payload = {
      status: "insufficient_data",
      model_used: null,
      horizon_hours: 24,
      points: [],
      metrics: null,
      required_hours: 336,
      available_hours: 3,
      notes: ["need more data"],
    };
    mockFetch.mockImplementation(jsonResponse(payload));
    const r = await api.mlForecast();
    expect(r.status).toBe("insufficient_data");
    expect(r.points).toHaveLength(0);
    expect(r.available_hours).toBe(3);
  });
});

describe("synthetic demo endpoints", () => {
  it("demo forecast hits the isolated demo route", async () => {
    mockFetch.mockImplementation(
      jsonResponse({
        status: "ok",
        data_source: "synthetic_demo",
        model_used: "hgb",
        horizon_hours: 24,
        points: [],
        metrics: null,
        required_hours: 336,
        available_hours: 400,
        notes: [],
      }),
    );
    const r = await api.mlDemoForecast(24);
    expect(r.data_source).toBe("synthetic_demo");
    const url = mockFetch.mock.calls[0][0] as string;
    expect(url).toBe("/api/v1/ml/demo/forecast?horizon=24");
    expect(url).not.toContain("/api/v1/ml/forecast");
  });

  it("demo anomalies/readiness/model hit demo routes only", async () => {
    mockFetch.mockImplementation(jsonResponse({ count: 0, anomalies: [] }));
    await api.mlDemoAnomalies(400);
    expect(mockFetch.mock.calls[0][0]).toBe(
      "/api/v1/ml/demo/anomalies?hours=400",
    );
    mockFetch.mockImplementation(jsonResponse({ hourly_buckets: 400 }));
    await api.mlDemoReadiness();
    expect(mockFetch.mock.calls[1][0]).toBe("/api/v1/ml/demo/readiness");
    mockFetch.mockImplementation(jsonResponse({ available: true }));
    await api.mlDemoModel();
    expect(mockFetch.mock.calls[2][0]).toBe("/api/v1/ml/demo/model");
  });
});

describe("timestamp handling", () => {
  it("parses UTC ISO forecast timestamps to the same instant", () => {
    // backend emits "+00:00" offsets; charts convert via epoch ms
    const a = new Date("2026-12-18T17:00:00+00:00").getTime();
    const b = new Date("2026-12-18T17:00:00Z").getTime();
    expect(a).toBe(b);
    // consecutive hourly forecast points are exactly 3600000 ms apart
    const c = new Date("2026-12-18T18:00:00+00:00").getTime();
    expect(c - a).toBe(3600000);
  });
});
