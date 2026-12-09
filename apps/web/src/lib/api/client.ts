import { getWebEnvConfig } from "@/lib/config/env";
import type {
  ApiErrorEnvelope,
  AuthSessionResponse,
  CurrentUserResponse,
  HealthResponse,
  OrganizationListItem,
  OrganizationMember,
  OrganizationResponse,
  ReadinessResponse,
  SwitchOrganizationResponse,
  UserResponse,
} from "@/types/api";

export class ApiClientError extends Error {
  readonly code: string;
  readonly status: number;
  readonly correlationId: string | null;
  readonly details: Record<string, unknown>;

  constructor(params: {
    code: string;
    message: string;
    status: number;
    correlationId?: string | null;
    details?: Record<string, unknown>;
  }) {
    super(params.message);
    this.name = "ApiClientError";
    this.code = params.code;
    this.status = params.status;
    this.correlationId = params.correlationId ?? null;
    this.details = params.details ?? {};
  }
}

export interface ApiClientOptions {
  baseUrl?: string;
  fetchImpl?: typeof fetch;
}

const MUTATION_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

function readBrowserCookie(name: string): string | null {
  if (typeof document === "undefined" || !document.cookie) {
    return null;
  }
  const prefix = `${name}=`;
  for (const part of document.cookie.split(";")) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return null;
}

function isErrorEnvelope(payload: unknown): payload is ApiErrorEnvelope {
  if (typeof payload !== "object" || payload === null) {
    return false;
  }
  const maybeError = (payload as Record<string, unknown>).error;
  return (
    typeof maybeError === "object" &&
    maybeError !== null &&
    typeof (maybeError as Record<string, unknown>).code === "string" &&
    typeof (maybeError as Record<string, unknown>).message === "string"
  );
}

export class MatrixApiClient {
  private readonly baseUrl: string;
  private readonly fetchImpl: typeof fetch;

  constructor(options: ApiClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? getWebEnvConfig().apiBaseUrl).replace(
      /\/+$/,
      ""
    );
    this.fetchImpl = options.fetchImpl ?? fetch;
  }

  async request<T>(path: string, init?: RequestInit): Promise<T> {
    const normalizedPath = path.startsWith("/") ? path : `/${path}`;
    const url = `${this.baseUrl}${normalizedPath}`;
    const method = (init?.method ?? "GET").toUpperCase();

    const headers = new Headers(init?.headers);
    if (!headers.has("Accept")) {
      headers.set("Accept", "application/json");
    }
    if (init?.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    if (MUTATION_METHODS.has(method) && !headers.has("X-CSRF-Token")) {
      const csrf = readBrowserCookie("matrix_csrf_token");
      if (csrf) {
        headers.set("X-CSRF-Token", csrf);
      }
    }

    let response: Response;
    try {
      response = await this.fetchImpl(url, {
        ...init,
        method,
        headers,
        credentials: "include",
        cache: "no-store",
      });
    } catch {
      throw new ApiClientError({
        code: "NETWORK_UNREACHABLE",
        message: "Unable to reach the MatriX backend API.",
        status: 0,
      });
    }

    const headerCorrelationId = response.headers.get("X-Correlation-ID");
    let body: unknown = null;
    const contentType = response.headers.get("content-type") ?? "";
    if (contentType.includes("application/json")) {
      try {
        body = await response.json();
      } catch {
        body = null;
      }
    }

    if (!response.ok) {
      if (isErrorEnvelope(body)) {
        throw new ApiClientError({
          code: body.error.code,
          message: body.error.message,
          status: response.status,
          correlationId: body.error.correlation_id || headerCorrelationId,
          details: body.error.details ?? {},
        });
      }
      throw new ApiClientError({
        code: "HTTP_ERROR",
        message: `Request failed with HTTP ${response.status}.`,
        status: response.status,
        correlationId: headerCorrelationId,
      });
    }

    return body as T;
  }

  getHealth(verbose = true): Promise<HealthResponse> {
    const query = verbose ? "?verbose=true" : "";
    return this.request<HealthResponse>(`/api/v1/health${query}`);
  }

  getReadiness(): Promise<ReadinessResponse> {
    return this.request<ReadinessResponse>("/api/v1/ready");
  }

  register(payload: {
    email: string;
    full_name: string;
    password: string;
  }): Promise<UserResponse> {
    return this.request<UserResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  login(payload: {
    email: string;
    password: string;
  }): Promise<AuthSessionResponse> {
    return this.request<AuthSessionResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  refreshSession(): Promise<AuthSessionResponse> {
    return this.request<AuthSessionResponse>("/api/v1/auth/refresh", {
      method: "POST",
    });
  }

  logout(): Promise<{ status: string }> {
    return this.request<{ status: string }>("/api/v1/auth/logout", {
      method: "POST",
    });
  }

  getCurrentUser(organizationId?: string | null): Promise<CurrentUserResponse> {
    const headers: Record<string, string> = {};
    if (organizationId) {
      headers["X-Organization-ID"] = organizationId;
    }
    return this.request<CurrentUserResponse>("/api/v1/users/me", { headers });
  }

  listOrganizations(): Promise<OrganizationListItem[]> {
    return this.request<OrganizationListItem[]>("/api/v1/organizations");
  }

  createOrganization(payload: {
    name: string;
    industry_key: string;
  }): Promise<OrganizationResponse> {
    return this.request<OrganizationResponse>("/api/v1/organizations", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  switchOrganization(
    organizationId: string
  ): Promise<SwitchOrganizationResponse> {
    return this.request<SwitchOrganizationResponse>(
      "/api/v1/organizations/switch",
      {
        method: "POST",
        body: JSON.stringify({ organization_id: organizationId }),
      }
    );
  }

  listOrganizationMembers(
    organizationId: string
  ): Promise<OrganizationMember[]> {
    return this.request<OrganizationMember[]>(
      `/api/v1/organizations/${encodeURIComponent(organizationId)}/members`,
      {
        headers: { "X-Organization-ID": organizationId },
      }
    );
  }

  addOrganizationMember(
    organizationId: string,
    payload: { email: string; role_code: string }
  ): Promise<OrganizationMember> {
    return this.request<OrganizationMember>(
      `/api/v1/organizations/${encodeURIComponent(organizationId)}/members`,
      {
        method: "POST",
        headers: { "X-Organization-ID": organizationId },
        body: JSON.stringify(payload),
      }
    );
  }

  updateOrganizationMember(
    organizationId: string,
    membershipId: string,
    payload: { role_code?: string; status?: string }
  ): Promise<OrganizationMember> {
    return this.request<OrganizationMember>(
      `/api/v1/organizations/${encodeURIComponent(organizationId)}/members/${encodeURIComponent(membershipId)}`,
      {
        method: "PATCH",
        headers: { "X-Organization-ID": organizationId },
        body: JSON.stringify(payload),
      }
    );
  }
}

export const matrixApiClient = new MatrixApiClient();

