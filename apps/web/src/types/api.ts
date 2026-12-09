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

