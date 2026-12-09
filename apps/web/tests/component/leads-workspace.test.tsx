import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "@/features/auth/auth-context";
import { LeadWorkspace } from "@/features/leads/lead-workspace";
import { matrixApiClient } from "@/lib/api/client";

const OWNER_SESSION = {
  user: {
    id: "u-owner",
    email: "owner@example.com",
    full_name: "Owner User",
    is_active: true,
    is_platform_super_admin: false,
    created_at: "2026-12-09T00:00:00Z",
  },
  active_organization_id: "org-1",
  active_role_code: "owner",
  active_permissions: [
    "org.read",
    "org.members.read",
    "org.teams.read",
    "crm.records.read",
    "crm.records.write",
    "crm.records.assign",
    "crm.records.archive",
    "crm.fields.read",
  ],
  memberships: [
    {
      membership_id: "mem-owner",
      organization_id: "org-1",
      organization_name: "MatriX Pilot",
      organization_slug: "matrix-pilot",
      industry_key: "general",
      organization_status: "active",
      role_code: "owner",
      membership_status: "active",
      permissions: [
        "org.read",
        "org.members.read",
        "org.teams.read",
        "crm.records.read",
        "crm.records.write",
        "crm.records.assign",
        "crm.records.archive",
        "crm.fields.read",
      ],
    },
  ],
};

describe("LeadWorkspace", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(matrixApiClient, "getCurrentUser").mockResolvedValue(OWNER_SESSION);
    vi.spyOn(matrixApiClient, "listOrganizationMembers").mockResolvedValue([
      {
        membership_id: "mem-owner",
        organization_id: "org-1",
        user_id: "u-owner",
        email: "owner@example.com",
        full_name: "Owner User",
        role_code: "owner",
        status: "active",
        created_at: "2026-12-09T00:00:00Z",
      },
    ]);
    vi.spyOn(matrixApiClient, "listTeams").mockResolvedValue([
      {
        id: "team-1",
        organization_id: "org-1",
        name: "Inbound Desk",
        description: null,
        status: "active",
        created_at: "2026-12-09T00:00:00Z",
        updated_at: "2026-12-09T00:00:00Z",
      },
    ]);
    vi.spyOn(matrixApiClient, "listCustomFieldDefinitions").mockResolvedValue([
      {
        id: "cf-1",
        organization_id: "org-1",
        entity_type: "lead",
        field_key: "campaign_code",
        label: "Campaign Code",
        field_type: "text",
        is_required: true,
        options: null,
        status: "active",
        archived_at: null,
        created_at: "2026-12-09T00:00:00Z",
        updated_at: "2026-12-09T00:00:00Z",
      },
      {
        id: "cf-2",
        organization_id: "org-1",
        entity_type: "lead",
        field_key: "budget",
        label: "Budget",
        field_type: "currency",
        is_required: false,
        options: null,
        status: "active",
        archived_at: null,
        created_at: "2026-12-09T00:00:00Z",
        updated_at: "2026-12-09T00:00:00Z",
      },
    ]);
  });

  it("renders lead list, creates lead with dynamic custom fields, and archives with confirmation", async () => {
    const initialLead = {
      id: "lead-1",
      organization_id: "org-1",
      first_name: "Priya",
      last_name: "Nair",
      display_name: "Priya Nair",
      company_name: "Nair Clinic",
      email: "priya@nair.example",
      phone: "+91-98000-11111",
      alternate_phone: null,
      website: null,
      industry: "Healthcare",
      source: "referral",
      lead_status: "new",
      description: "Initial inquiry",
      owner_membership_id: "mem-owner",
      assigned_team_id: "team-1",
      status: "active",
      archived_at: null,
      created_by_user_id: "u-owner",
      created_at: "2026-12-09T10:00:00Z",
      updated_at: "2026-12-09T10:00:00Z",
      custom_fields: {
        campaign_code: "HLTH-1",
        budget: { amount: "5000.0000", currency: "USD" },
      },
    };
    const createdLead = {
      ...initialLead,
      id: "lead-2",
      first_name: "Aarav",
      last_name: "Sen",
      display_name: "Aarav Sen",
      custom_fields: { campaign_code: "HLTH-2" },
    };

    const listSpy = vi
      .spyOn(matrixApiClient, "listLeads")
      .mockResolvedValueOnce({
        items: [initialLead],
        total: 1,
        limit: 10,
        offset: 0,
      })
      .mockResolvedValue({
        items: [createdLead, initialLead],
        total: 2,
        limit: 10,
        offset: 0,
      });

    const createSpy = vi
      .spyOn(matrixApiClient, "createLead")
      .mockResolvedValue(createdLead);
    vi.spyOn(matrixApiClient, "getLead").mockResolvedValue(initialLead);
    vi.spyOn(matrixApiClient, "listLeadHistory").mockResolvedValue([
      {
        id: "ev-1",
        event_type: "crm.lead.created",
        actor_user_id: "u-owner",
        outcome: "success",
        correlation_id: "corr-1",
        metadata: { lead_status: "new" },
        created_at: "2026-12-09T10:00:00Z",
      },
    ]);
    const archiveSpy = vi
      .spyOn(matrixApiClient, "archiveLead")
      .mockResolvedValue({ ...createdLead, status: "archived" });

    render(
      <AuthProvider>
        <LeadWorkspace />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Priya Nair")).toBeInTheDocument();
    });
    expect(listSpy).toHaveBeenCalledTimes(1);

    // Open Create Lead form and submit with required custom field.
    fireEvent.click(screen.getByTestId("new-lead-btn"));
    fireEvent.change(screen.getByLabelText("First Name *"), {
      target: { value: "Aarav" },
    });
    fireEvent.change(screen.getByLabelText("Campaign Code *"), {
      target: { value: "HLTH-2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create Lead" }));

    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledWith(
        "org-1",
        expect.objectContaining({
          first_name: "Aarav",
          custom_fields: expect.objectContaining({ campaign_code: "HLTH-2" }),
        })
      );
    });

    // Archive requires confirmation before calling API.
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Archive" })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: "Archive" }));
    expect(archiveSpy).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Confirm Archive" }));
    await waitFor(() => {
      expect(archiveSpy).toHaveBeenCalledWith("org-1", "lead-2");
    });
  });
});
