import { getWebEnvConfig } from "@/lib/config/env";
import type {
  AccountListResponse,
  ApiErrorEnvelope,
  AuthSessionResponse,
  ContactListResponse,
  CreatePipelinePayload,
  CreateStagePayload,
  CurrentUserResponse,
  CustomFieldDefinition,
  HealthResponse,
  LeadHistoryEvent,
  LeadListResponse,
  LeadPayload,
  LeadResponse,
  OpportunityHistoryEvent,
  OpportunityListResponse,
  OpportunityPayload,
  OpportunityResponse,
  OrganizationListItem,
  OrganizationMember,
  OrganizationResponse,
  PipelineResponse,
  PipelineStageResponse,
  ReadinessResponse,
  SwitchOrganizationResponse,
  TeamResponse,
  TransitionStagePayload,
  UpdatePipelinePayload,
  UpdateStagePayload,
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

  listTeams(organizationId: string): Promise<TeamResponse[]> {
    return this.request<TeamResponse[]>("/api/v1/teams", {
      headers: { "X-Organization-ID": organizationId },
    });
  }

  listCustomFieldDefinitions(
    organizationId: string,
    entityType: string,
    includeArchived = false
  ): Promise<CustomFieldDefinition[]> {
    const query = new URLSearchParams({
      entity_type: entityType,
      include_archived: String(includeArchived),
    });
    return this.request<CustomFieldDefinition[]>(
      `/api/v1/custom-fields?${query.toString()}`,
      {
        headers: { "X-Organization-ID": organizationId },
      }
    );
  }

  listLeads(
    organizationId: string,
    params: {
      status?: string;
      lead_status?: string;
      search?: string;
      limit?: number;
      offset?: number;
    } = {}
  ): Promise<LeadListResponse> {
    const query = new URLSearchParams();
    if (params.status) query.set("status", params.status);
    if (params.lead_status) query.set("lead_status", params.lead_status);
    if (params.search) query.set("search", params.search);
    if (params.limit !== undefined) query.set("limit", String(params.limit));
    if (params.offset !== undefined) query.set("offset", String(params.offset));
    const qs = query.toString();
    return this.request<LeadListResponse>(
      `/api/v1/leads${qs ? `?${qs}` : ""}`,
      {
        headers: { "X-Organization-ID": organizationId },
      }
    );
  }

  getLead(organizationId: string, leadId: string): Promise<LeadResponse> {
    return this.request<LeadResponse>(
      `/api/v1/leads/${encodeURIComponent(leadId)}`,
      {
        headers: { "X-Organization-ID": organizationId },
      }
    );
  }

  createLead(
    organizationId: string,
    payload: LeadPayload & { first_name: string }
  ): Promise<LeadResponse> {
    return this.request<LeadResponse>("/api/v1/leads", {
      method: "POST",
      headers: { "X-Organization-ID": organizationId },
      body: JSON.stringify(payload),
    });
  }

  updateLead(
    organizationId: string,
    leadId: string,
    payload: LeadPayload
  ): Promise<LeadResponse> {
    return this.request<LeadResponse>(
      `/api/v1/leads/${encodeURIComponent(leadId)}`,
      {
        method: "PATCH",
        headers: { "X-Organization-ID": organizationId },
        body: JSON.stringify(payload),
      }
    );
  }

  archiveLead(organizationId: string, leadId: string): Promise<LeadResponse> {
    return this.request<LeadResponse>(
      `/api/v1/leads/${encodeURIComponent(leadId)}/archive`,
      {
        method: "POST",
        headers: { "X-Organization-ID": organizationId },
      }
    );
  }

  listLeadHistory(
    organizationId: string,
    leadId: string
  ): Promise<LeadHistoryEvent[]> {
    return this.request<LeadHistoryEvent[]>(
      `/api/v1/leads/${encodeURIComponent(leadId)}/history`,
      {
        headers: { "X-Organization-ID": organizationId },
      }
    );
  }

  listAccounts(
    organizationId: string,
    params: { status?: string; limit?: number; offset?: number } = {}
  ): Promise<AccountListResponse> {
    const query = new URLSearchParams();
    if (params.status) query.set("status", params.status);
    if (params.limit !== undefined) query.set("limit", String(params.limit));
    if (params.offset !== undefined) query.set("offset", String(params.offset));
    const qs = query.toString();
    return this.request<AccountListResponse>(
      `/api/v1/accounts${qs ? `?${qs}` : ""}`,
      { headers: { "X-Organization-ID": organizationId } }
    );
  }

  listContacts(
    organizationId: string,
    params: { status?: string; limit?: number; offset?: number } = {}
  ): Promise<ContactListResponse> {
    const query = new URLSearchParams();
    if (params.status) query.set("status", params.status);
    if (params.limit !== undefined) query.set("limit", String(params.limit));
    if (params.offset !== undefined) query.set("offset", String(params.offset));
    const qs = query.toString();
    return this.request<ContactListResponse>(
      `/api/v1/contacts${qs ? `?${qs}` : ""}`,
      { headers: { "X-Organization-ID": organizationId } }
    );
  }

  listPipelines(
    organizationId: string,
    includeArchived = false
  ): Promise<PipelineResponse[]> {
    const query = new URLSearchParams({
      include_archived: String(includeArchived),
    });
    return this.request<PipelineResponse[]>(
      `/api/v1/pipelines?${query.toString()}`,
      { headers: { "X-Organization-ID": organizationId } }
    );
  }

  createPipeline(
    organizationId: string,
    payload: CreatePipelinePayload
  ): Promise<PipelineResponse> {
    return this.request<PipelineResponse>("/api/v1/pipelines", {
      method: "POST",
      headers: { "X-Organization-ID": organizationId },
      body: JSON.stringify(payload),
    });
  }

  updatePipeline(
    organizationId: string,
    pipelineId: string,
    payload: UpdatePipelinePayload
  ): Promise<PipelineResponse> {
    return this.request<PipelineResponse>(
      `/api/v1/pipelines/${encodeURIComponent(pipelineId)}`,
      {
        method: "PATCH",
        headers: { "X-Organization-ID": organizationId },
        body: JSON.stringify(payload),
      }
    );
  }

  archivePipeline(
    organizationId: string,
    pipelineId: string
  ): Promise<PipelineResponse> {
    return this.request<PipelineResponse>(
      `/api/v1/pipelines/${encodeURIComponent(pipelineId)}/archive`,
      {
        method: "POST",
        headers: { "X-Organization-ID": organizationId },
      }
    );
  }

  createPipelineStage(
    organizationId: string,
    pipelineId: string,
    payload: CreateStagePayload
  ): Promise<PipelineStageResponse> {
    return this.request<PipelineStageResponse>(
      `/api/v1/pipelines/${encodeURIComponent(pipelineId)}/stages`,
      {
        method: "POST",
        headers: { "X-Organization-ID": organizationId },
        body: JSON.stringify(payload),
      }
    );
  }

  updatePipelineStage(
    organizationId: string,
    pipelineId: string,
    stageId: string,
    payload: UpdateStagePayload
  ): Promise<PipelineStageResponse> {
    return this.request<PipelineStageResponse>(
      `/api/v1/pipelines/${encodeURIComponent(pipelineId)}/stages/${encodeURIComponent(stageId)}`,
      {
        method: "PATCH",
        headers: { "X-Organization-ID": organizationId },
        body: JSON.stringify(payload),
      }
    );
  }

  reorderPipelineStages(
    organizationId: string,
    pipelineId: string,
    stageIds: string[]
  ): Promise<PipelineStageResponse[]> {
    return this.request<PipelineStageResponse[]>(
      `/api/v1/pipelines/${encodeURIComponent(pipelineId)}/stages/reorder`,
      {
        method: "POST",
        headers: { "X-Organization-ID": organizationId },
        body: JSON.stringify({ stage_ids: stageIds }),
      }
    );
  }

  deactivatePipelineStage(
    organizationId: string,
    pipelineId: string,
    stageId: string
  ): Promise<PipelineStageResponse> {
    return this.request<PipelineStageResponse>(
      `/api/v1/pipelines/${encodeURIComponent(pipelineId)}/stages/${encodeURIComponent(stageId)}/deactivate`,
      {
        method: "POST",
        headers: { "X-Organization-ID": organizationId },
      }
    );
  }

  reactivatePipelineStage(
    organizationId: string,
    pipelineId: string,
    stageId: string
  ): Promise<PipelineStageResponse> {
    return this.request<PipelineStageResponse>(
      `/api/v1/pipelines/${encodeURIComponent(pipelineId)}/stages/${encodeURIComponent(stageId)}/reactivate`,
      {
        method: "POST",
        headers: { "X-Organization-ID": organizationId },
      }
    );
  }

  listOpportunities(
    organizationId: string,
    params: {
      status?: string;
      pipeline_id?: string;
      stage_id?: string;
      search?: string;
      limit?: number;
      offset?: number;
    } = {}
  ): Promise<OpportunityListResponse> {
    const query = new URLSearchParams();
    if (params.status) query.set("status", params.status);
    if (params.pipeline_id) query.set("pipeline_id", params.pipeline_id);
    if (params.stage_id) query.set("stage_id", params.stage_id);
    if (params.search) query.set("search", params.search);
    if (params.limit !== undefined) query.set("limit", String(params.limit));
    if (params.offset !== undefined) query.set("offset", String(params.offset));
    const qs = query.toString();
    return this.request<OpportunityListResponse>(
      `/api/v1/opportunities${qs ? `?${qs}` : ""}`,
      { headers: { "X-Organization-ID": organizationId } }
    );
  }

  getOpportunity(
    organizationId: string,
    opportunityId: string
  ): Promise<OpportunityResponse> {
    return this.request<OpportunityResponse>(
      `/api/v1/opportunities/${encodeURIComponent(opportunityId)}`,
      { headers: { "X-Organization-ID": organizationId } }
    );
  }

  createOpportunity(
    organizationId: string,
    payload: OpportunityPayload & { title: string }
  ): Promise<OpportunityResponse> {
    return this.request<OpportunityResponse>("/api/v1/opportunities", {
      method: "POST",
      headers: { "X-Organization-ID": organizationId },
      body: JSON.stringify(payload),
    });
  }

  updateOpportunity(
    organizationId: string,
    opportunityId: string,
    payload: OpportunityPayload
  ): Promise<OpportunityResponse> {
    return this.request<OpportunityResponse>(
      `/api/v1/opportunities/${encodeURIComponent(opportunityId)}`,
      {
        method: "PATCH",
        headers: { "X-Organization-ID": organizationId },
        body: JSON.stringify(payload),
      }
    );
  }

  transitionOpportunityStage(
    organizationId: string,
    opportunityId: string,
    payload: TransitionStagePayload
  ): Promise<OpportunityResponse> {
    return this.request<OpportunityResponse>(
      `/api/v1/opportunities/${encodeURIComponent(opportunityId)}/transition`,
      {
        method: "POST",
        headers: { "X-Organization-ID": organizationId },
        body: JSON.stringify(payload),
      }
    );
  }

  archiveOpportunity(
    organizationId: string,
    opportunityId: string
  ): Promise<OpportunityResponse> {
    return this.request<OpportunityResponse>(
      `/api/v1/opportunities/${encodeURIComponent(opportunityId)}/archive`,
      {
        method: "POST",
        headers: { "X-Organization-ID": organizationId },
      }
    );
  }

  listOpportunityHistory(
    organizationId: string,
    opportunityId: string
  ): Promise<OpportunityHistoryEvent[]> {
    return this.request<OpportunityHistoryEvent[]>(
      `/api/v1/opportunities/${encodeURIComponent(opportunityId)}/history`,
      { headers: { "X-Organization-ID": organizationId } }
    );
  }
}

export const matrixApiClient = new MatrixApiClient();

