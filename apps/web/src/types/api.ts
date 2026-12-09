export interface HealthResponse {
  status: string;
  service: string;
  environment: string;
  timestamp: string;
  api_version: string | null;
}

export interface ReadinessResponse {
  status: string;
  database: string;
  timestamp: string;
}

export interface ApiErrorDetail {
  code: string;
  message: string;
  correlation_id: string;
  details: Record<string, unknown>;
}

export interface ApiErrorEnvelope {
  error: ApiErrorDetail;
}

export interface UserResponse {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_platform_super_admin: boolean;
  created_at: string;
}

export interface AuthSessionResponse {
  user: UserResponse;
  token_type: string;
  active_organization_id: string | null;
}

export interface MembershipSummary {
  membership_id: string;
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  industry_key: string;
  organization_status: string;
  role_code: string;
  membership_status: string;
  permissions: string[];
}

export interface CurrentUserResponse {
  user: UserResponse;
  active_organization_id: string | null;
  active_role_code: string | null;
  active_permissions: string[];
  memberships: MembershipSummary[];
}

export interface OrganizationResponse {
  id: string;
  name: string;
  slug: string;
  industry_key: string;
  status: string;
  owner_user_id: string;
  created_at: string;
}

export interface OrganizationListItem {
  organization: OrganizationResponse;
  membership_id: string;
  role_code: string;
  membership_status: string;
  permissions: string[];
}

export interface SwitchOrganizationResponse {
  organization: OrganizationResponse;
  membership_id: string;
  role_code: string;
  permissions: string[];
}

export interface OrganizationMember {
  membership_id: string;
  organization_id: string;
  user_id: string;
  email: string;
  full_name: string;
  role_code: string;
  status: string;
  created_at: string;
}

export interface TeamResponse {
  id: string;
  organization_id: string;
  name: string;
  description: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export type CustomFieldType =
  | "text"
  | "long_text"
  | "integer"
  | "decimal"
  | "boolean"
  | "date"
  | "single_select"
  | "multi_select"
  | "url"
  | "email"
  | "phone"
  | "currency";

export interface CustomFieldDefinition {
  id: string;
  organization_id: string;
  entity_type: string;
  field_key: string;
  label: string;
  field_type: CustomFieldType;
  is_required: boolean;
  options: string[] | null;
  status: string;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface CurrencyFieldValue {
  amount: string;
  currency: string;
}

export interface LeadResponse {
  id: string;
  organization_id: string;
  first_name: string;
  last_name: string | null;
  display_name: string;
  company_name: string | null;
  email: string | null;
  phone: string | null;
  alternate_phone: string | null;
  website: string | null;
  industry: string | null;
  source: string | null;
  lead_status: string;
  description: string | null;
  owner_membership_id: string | null;
  assigned_team_id: string | null;
  status: string;
  archived_at: string | null;
  created_by_user_id: string | null;
  created_at: string;
  updated_at: string;
  custom_fields: Record<string, unknown>;
}

export interface LeadListResponse {
  items: LeadResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface LeadHistoryEvent {
  id: string;
  event_type: string;
  actor_user_id: string | null;
  outcome: string;
  correlation_id: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface LeadPayload {
  first_name?: string;
  last_name?: string | null;
  display_name?: string | null;
  company_name?: string | null;
  email?: string | null;
  phone?: string | null;
  alternate_phone?: string | null;
  website?: string | null;
  industry?: string | null;
  source?: string | null;
  lead_status?: string;
  description?: string | null;
  owner_membership_id?: string | null;
  assigned_team_id?: string | null;
  custom_fields?: Record<string, unknown>;
}

export interface PipelineStageResponse {
  id: string;
  organization_id: string;
  pipeline_id: string;
  name: string;
  stage_category: "open" | "won" | "lost" | string;
  display_order: number;
  required_fields: string[];
  requires_lost_reason: boolean;
  is_active: boolean;
  deactivated_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PipelineResponse {
  id: string;
  organization_id: string;
  name: string;
  description: string | null;
  is_default: boolean;
  status: string;
  archived_at: string | null;
  created_by_user_id: string | null;
  created_at: string;
  updated_at: string;
  stages: PipelineStageResponse[];
}

export interface StageDefinitionPayload {
  name: string;
  stage_category: "open" | "won" | "lost";
  required_fields?: string[];
  requires_lost_reason?: boolean;
}

export interface CreatePipelinePayload {
  name: string;
  description?: string | null;
  is_default?: boolean;
  stages?: StageDefinitionPayload[];
}

export interface UpdatePipelinePayload {
  name?: string;
  description?: string | null;
  is_default?: boolean;
}

export interface CreateStagePayload {
  name: string;
  stage_category?: "open" | "won" | "lost";
  display_order?: number;
  required_fields?: string[];
  requires_lost_reason?: boolean;
}

export interface UpdateStagePayload {
  name?: string;
  stage_category?: "open" | "won" | "lost";
  required_fields?: string[];
  requires_lost_reason?: boolean;
}

export interface OpportunityResponse {
  id: string;
  organization_id: string;
  title: string;
  description: string | null;
  pipeline_id: string;
  pipeline_name: string | null;
  stage_id: string;
  stage_name: string | null;
  stage_category: string | null;
  amount: string | null;
  currency_code: string | null;
  expected_close_date: string | null;
  lost_reason: string | null;
  closed_at: string | null;
  owner_membership_id: string | null;
  assigned_team_id: string | null;
  account_id: string | null;
  contact_id: string | null;
  lead_id: string | null;
  status: string;
  archived_at: string | null;
  created_by_user_id: string | null;
  created_at: string;
  updated_at: string;
  custom_fields: Record<string, unknown>;
}

export interface OpportunityListResponse {
  items: OpportunityResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface OpportunityHistoryEvent {
  id: string;
  event_type: string;
  actor_user_id: string | null;
  outcome: string;
  correlation_id: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface OpportunityPayload {
  title?: string;
  description?: string | null;
  pipeline_id?: string | null;
  stage_id?: string | null;
  amount?: string | null;
  currency_code?: string | null;
  expected_close_date?: string | null;
  lost_reason?: string | null;
  owner_membership_id?: string | null;
  assigned_team_id?: string | null;
  account_id?: string | null;
  contact_id?: string | null;
  lead_id?: string | null;
  custom_fields?: Record<string, unknown>;
}

export interface TransitionStagePayload {
  stage_id: string;
  pipeline_id?: string | null;
  amount?: string | null;
  currency_code?: string | null;
  expected_close_date?: string | null;
  lost_reason?: string | null;
  description?: string | null;
  custom_fields?: Record<string, unknown>;
}

export interface AccountSummaryItem {
  id: string;
  name: string;
  status: string;
}

export interface AccountListResponse {
  items: AccountSummaryItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface ContactSummaryItem {
  id: string;
  display_name: string;
  email: string | null;
  status: string;
}

export interface ContactListResponse {
  items: ContactSummaryItem[];
  total: number;
  limit: number;
  offset: number;
}

