import { describe, expect, it, vi } from "vitest";

import { ApiClientError, MatrixApiClient } from "@/lib/api/client";
import { getWebEnvConfig } from "@/lib/config/env";

describe("getWebEnvConfig", () => {
  it("defaults cleanly and strips trailing slashes", () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://127.0.0.1:8000/");
    const config = getWebEnvConfig();
    expect(config.apiBaseUrl).toBe("http://127.0.0.1:8000");
    vi.unstubAllEnvs();
  });

  it("rejects invalid NEXT_PUBLIC_API_BASE_URL values", () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "not-a-valid-url");
    expect(() => getWebEnvConfig()).toThrow(/Invalid NEXT_PUBLIC_API_BASE_URL/);
    vi.unstubAllEnvs();
  });
});

describe("MatrixApiClient", () => {
  it("requests /api/v1/health and parses JSON", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          status: "ok",
          service: "MatriX API",
          environment: "test",
          timestamp: "2026-12-09T00:00:00Z",
          api_version: "v1",
        }),
        {
          status: 200,
          headers: {
            "content-type": "application/json",
            "X-Correlation-ID": "corr-123",
          },
        }
      )
    );

    const client = new MatrixApiClient({
      baseUrl: "http://127.0.0.1:8000",
      fetchImpl: mockFetch as unknown as typeof fetch,
    });

    const result = await client.getHealth();
    expect(mockFetch).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/api/v1/health?verbose=true",
      expect.objectContaining({ cache: "no-store" })
    );
    expect(result.status).toBe("ok");
  });

  it("maps FastAPI error envelopes to ApiClientError", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: "DATABASE_UNAVAILABLE",
            message: "Database service is currently unavailable.",
            correlation_id: "corr-503",
            details: {},
          },
        }),
        {
          status: 503,
          headers: { "content-type": "application/json" },
        }
      )
    );

    const client = new MatrixApiClient({
      baseUrl: "http://127.0.0.1:8000",
      fetchImpl: mockFetch as unknown as typeof fetch,
    });

    await expect(client.getReadiness()).rejects.toMatchObject({
      name: "ApiClientError",
      code: "DATABASE_UNAVAILABLE",
      status: 503,
      correlationId: "corr-503",
    });
  });

  it("maps network failures to NETWORK_UNREACHABLE", async () => {
    const mockFetch = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    const client = new MatrixApiClient({
      baseUrl: "http://127.0.0.1:8000",
      fetchImpl: mockFetch as unknown as typeof fetch,
    });

    await expect(client.getHealth()).rejects.toBeInstanceOf(ApiClientError);
    await expect(client.getHealth()).rejects.toMatchObject({
      code: "NETWORK_UNREACHABLE",
      status: 0,
    });
  });

  it("includes credentials and X-CSRF-Token cookie on mutation requests", async () => {
    document.cookie = "matrix_csrf_token=csrf-abc-123; path=/";
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ status: "logged_out" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      })
    );
    const client = new MatrixApiClient({
      baseUrl: "http://127.0.0.1:8000",
      fetchImpl: mockFetch as unknown as typeof fetch,
    });

    await client.logout();
    const [, init] = mockFetch.mock.calls[0] as [string, RequestInit];
    expect(init.credentials).toBe("include");
    expect((init.headers as Headers).get("X-CSRF-Token")).toBe("csrf-abc-123");
  });

  it("sends X-Organization-ID and CSRF headers on Lead API calls", async () => {
    document.cookie = "matrix_csrf_token=csrf-lead-999; path=/";
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: "lead-1", first_name: "Ana" }), {
        status: 201,
        headers: { "content-type": "application/json" },
      })
    );
    const client = new MatrixApiClient({
      baseUrl: "http://127.0.0.1:8000",
      fetchImpl: mockFetch as unknown as typeof fetch,
    });

    await client.createLead("org-123", {
      first_name: "Ana",
      source: "web",
      custom_fields: { campaign_code: "C1" },
    });
    const [url, init] = mockFetch.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://127.0.0.1:8000/api/v1/leads");
    const headers = init.headers as Headers;
    expect(headers.get("X-Organization-ID")).toBe("org-123");
    expect(headers.get("X-CSRF-Token")).toBe("csrf-lead-999");
  });

  it("sends X-Organization-ID and CSRF headers on Pipeline and Opportunity API calls", async () => {
    document.cookie = "matrix_csrf_token=csrf-opp-321; path=/";
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: "opp-1", title: "Enterprise Renewal" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      })
    );
    const client = new MatrixApiClient({
      baseUrl: "http://127.0.0.1:8000",
      fetchImpl: mockFetch as unknown as typeof fetch,
    });

    await client.transitionOpportunityStage("org-999", "opp-1", {
      stage_id: "stage-lost",
      lost_reason: "Deferred",
    });
    const [url, init] = mockFetch.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://127.0.0.1:8000/api/v1/opportunities/opp-1/transition");
    const headers = init.headers as Headers;
    expect(headers.get("X-Organization-ID")).toBe("org-999");
    expect(headers.get("X-CSRF-Token")).toBe("csrf-opp-321");
  });
});

