import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "@/features/auth/auth-context";
import { OpportunityWorkspace } from "@/features/opportunities/opportunity-workspace";
import { PipelineWorkspace } from "@/features/pipelines/pipeline-workspace";
import { ApiClientError, matrixApiClient } from "@/lib/api/client";

const OWNER_SESSION = {
  user: {
    id: "u-owner",
    email: "owner@example.com",
    full_name: "Owner User",
    is_active: true,
    is_platform_super_admin: false,
    created_at: "2026-12-10T00:00:00Z",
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
    "crm.scope.org",
    "crm.fields.read",
    "crm.pipelines.read",
    "crm.pipelines.manage",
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
        "crm.scope.org",
        "crm.fields.read",
        "crm.pipelines.read",
        "crm.pipelines.manage",
      ],
    },
  ],
};

const PIPELINE_FIXTURE = {
  id: "pipe-1",
  organization_id: "org-1",
  name: "Standard Pipeline",
  description: "General default",
  is_default: true,
  status: "active",
  archived_at: null,
  created_by_user_id: "u-owner",
  created_at: "2026-12-10T00:00:00Z",
  updated_at: "2026-12-10T00:00:00Z",
  stages: [
    {
      id: "st-1",
      organization_id: "org-1",
      pipeline_id: "pipe-1",
      name: "Qualification",
      stage_category: "open",
      display_order: 1,
      required_fields: [],
      requires_lost_reason: false,
      is_active: true,
      deactivated_at: null,
      created_at: "2026-12-10T00:00:00Z",
      updated_at: "2026-12-10T00:00:00Z",
    },
    {
      id: "st-2",
      organization_id: "org-1",
      pipeline_id: "pipe-1",
      name: "Won / Completed",
      stage_category: "won",
      display_order: 2,
      required_fields: [],
      requires_lost_reason: false,
      is_active: true,
      deactivated_at: null,
      created_at: "2026-12-10T00:00:00Z",
      updated_at: "2026-12-10T00:00:00Z",
    },
  ],
};

describe("Slice 3 Workspaces", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(matrixApiClient, "getCurrentUser").mockResolvedValue(OWNER_SESSION);
    vi.spyOn(matrixApiClient, "listPipelines").mockResolvedValue([PIPELINE_FIXTURE]);
    vi.spyOn(matrixApiClient, "listOrganizationMembers").mockResolvedValue([
      {
        membership_id: "mem-owner",
        organization_id: "org-1",
        user_id: "u-owner",
        email: "owner@example.com",
        full_name: "Owner User",
        role_code: "owner",
        status: "active",
        created_at: "2026-12-10T00:00:00Z",
      },
    ]);
    vi.spyOn(matrixApiClient, "listTeams").mockResolvedValue([]);
    vi.spyOn(matrixApiClient, "listAccounts").mockResolvedValue({
      items: [],
      total: 0,
      limit: 100,
      offset: 0,
    });
    vi.spyOn(matrixApiClient, "listContacts").mockResolvedValue({
      items: [],
      total: 0,
      limit: 100,
      offset: 0,
    });
    vi.spyOn(matrixApiClient, "listLeads").mockResolvedValue({
      items: [],
      total: 0,
      limit: 100,
      offset: 0,
    });
    vi.spyOn(matrixApiClient, "listCustomFieldDefinitions").mockResolvedValue([
      {
        id: "cf-opp-1",
        organization_id: "org-1",
        entity_type: "opportunity",
        field_key: "deal_code",
        label: "Deal Code",
        field_type: "text",
        is_required: true,
        options: null,
        status: "active",
        archived_at: null,
        created_at: "2026-12-10T00:00:00Z",
        updated_at: "2026-12-10T00:00:00Z",
      },
    ]);
  });

  it("renders PipelineWorkspace and creates a custom pipeline", async () => {
    const createPipeSpy = vi
      .spyOn(matrixApiClient, "createPipeline")
      .mockResolvedValue({
        ...PIPELINE_FIXTURE,
        id: "pipe-2",
        name: "Custom Advisory",
        is_default: false,
      });

    render(
      <AuthProvider>
        <PipelineWorkspace />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getAllByText("Standard Pipeline").length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getByText("Qualification")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Pipeline Name *"), {
      target: { value: "Custom Advisory" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create Pipeline" }));

    await waitFor(() => {
      expect(createPipeSpy).toHaveBeenCalledWith(
        "org-1",
        expect.objectContaining({ name: "Custom Advisory" })
      );
    });
  });

  it("renders OpportunityWorkspace, creates opportunity with custom fields, and transitions stage", async () => {
    const oppCreated = {
      id: "opp-1",
      organization_id: "org-1",
      title: "Cloud Rollout",
      description: "Initial phase",
      pipeline_id: "pipe-1",
      pipeline_name: "Standard Pipeline",
      stage_id: "st-1",
      stage_name: "Qualification",
      stage_category: "open",
      amount: "12000.0000",
      currency_code: "USD",
      expected_close_date: null,
      lost_reason: null,
      closed_at: null,
      owner_membership_id: "mem-owner",
      assigned_team_id: null,
      account_id: null,
      contact_id: null,
      lead_id: null,
      status: "active",
      archived_at: null,
      created_by_user_id: "u-owner",
      created_at: "2026-12-10T00:00:00Z",
      updated_at: "2026-12-10T00:00:00Z",
      custom_fields: { deal_code: "D-101" },
    };

    vi.spyOn(matrixApiClient, "listOpportunities")
      .mockResolvedValueOnce({ items: [], total: 0, limit: 10, offset: 0 })
      .mockResolvedValue({ items: [oppCreated], total: 1, limit: 10, offset: 0 });
    const createSpy = vi
      .spyOn(matrixApiClient, "createOpportunity")
      .mockResolvedValue(oppCreated);
    vi.spyOn(matrixApiClient, "getOpportunity").mockResolvedValue(oppCreated);
    vi.spyOn(matrixApiClient, "listOpportunityHistory").mockResolvedValue([]);
    const transitionSpy = vi
      .spyOn(matrixApiClient, "transitionOpportunityStage")
      .mockResolvedValue({
        ...oppCreated,
        stage_id: "st-2",
        stage_name: "Won / Completed",
        stage_category: "won",
      });

    render(
      <AuthProvider>
        <OpportunityWorkspace />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("No matching opportunities")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "New Opportunity" }));
    fireEvent.change(screen.getByLabelText("Title *"), {
      target: { value: "Cloud Rollout" },
    });
    fireEvent.change(screen.getByLabelText(/Deal Code/), {
      target: { value: "D-101" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create Opportunity" }));

    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledWith(
        "org-1",
        expect.objectContaining({
          title: "Cloud Rollout",
          custom_fields: { deal_code: "D-101" },
        })
      );
    });

    await waitFor(() => {
      expect(screen.getByLabelText("Transition Stage")).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText("Transition Stage"), {
      target: { value: "st-2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Move Stage" }));

    await waitFor(() => {
      expect(transitionSpy).toHaveBeenCalledWith("org-1", "opp-1", {
        stage_id: "st-2",
        lost_reason: null,
      });
    });
  });

  it("handles inactive stages cleanly in PipelineWorkspace and supports stage configuration editing", async () => {
    const pipelineWithInactive = {
      ...PIPELINE_FIXTURE,
      stages: [
        {
          ...PIPELINE_FIXTURE.stages[0],
          id: "st-inactive",
          name: "Legacy Stage",
          display_order: 1,
          is_active: false,
          deactivated_at: "2026-12-10T00:00:00Z",
        },
        {
          ...PIPELINE_FIXTURE.stages[0],
          id: "st-1",
          name: "Qualification",
          display_order: 2,
          is_active: true,
        },
        {
          ...PIPELINE_FIXTURE.stages[1],
          id: "st-2",
          name: "Won / Completed",
          display_order: 3,
          is_active: true,
        },
      ],
    };

    vi.spyOn(matrixApiClient, "listPipelines").mockResolvedValue([pipelineWithInactive]);
    const updateStageSpy = vi
      .spyOn(matrixApiClient, "updatePipelineStage")
      .mockResolvedValue({
        ...pipelineWithInactive.stages[1],
        name: "Discovery Gate",
        required_fields: ["custom_fields.deal_code"],
        requires_lost_reason: true,
      });

    render(
      <AuthProvider>
        <PipelineWorkspace />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Qualification")).toBeInTheDocument();
    });

    const upButtons = screen.getAllByRole("button", { name: "Up" });
    const downButtons = screen.getAllByRole("button", { name: "Down" });
    expect(upButtons[0]).toBeDisabled();
    expect(downButtons[0]).not.toBeDisabled();
    expect(upButtons[1]).not.toBeDisabled();
    expect(downButtons[1]).toBeDisabled();

    fireEvent.click(screen.getAllByRole("button", { name: "Edit Stage" })[0]);
    fireEvent.change(screen.getByLabelText("Edit stage name"), {
      target: { value: "Discovery Gate" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => {
      expect(updateStageSpy).toHaveBeenCalledWith("org-1", "pipe-1", "st-1", {
        name: "Discovery Gate",
        stage_category: "open",
        required_fields: [],
        requires_lost_reason: false,
      });
    });
  });

  it("enforces read-only controls for Supervisor and surfaces API validation errors in OpportunityWorkspace", async () => {
    vi.spyOn(matrixApiClient, "getCurrentUser").mockResolvedValue({
      ...OWNER_SESSION,
      active_role_code: "supervisor",
      active_permissions: [
        "org.read",
        "org.teams.read",
        "crm.records.read",
        "crm.scope.team",
        "crm.fields.read",
        "crm.pipelines.read",
      ],
    });
    const oppRow = {
      id: "opp-ro",
      organization_id: "org-1",
      title: "Team A Opportunity",
      description: null,
      pipeline_id: "pipe-1",
      pipeline_name: "Standard Pipeline",
      stage_id: "st-1",
      stage_name: "Qualification",
      stage_category: "open",
      amount: "5000.0000",
      currency_code: "USD",
      expected_close_date: null,
      lost_reason: null,
      closed_at: null,
      owner_membership_id: "mem-owner",
      assigned_team_id: null,
      account_id: null,
      contact_id: null,
      lead_id: null,
      status: "active",
      archived_at: null,
      created_by_user_id: "u-owner",
      created_at: "2026-12-10T00:00:00Z",
      updated_at: "2026-12-10T00:00:00Z",
      custom_fields: {},
    };
    vi.spyOn(matrixApiClient, "listOpportunities").mockResolvedValue({
      items: [oppRow],
      total: 1,
      limit: 10,
      offset: 0,
    });
    vi.spyOn(matrixApiClient, "getOpportunity").mockResolvedValue(oppRow);
    vi.spyOn(matrixApiClient, "listOpportunityHistory").mockResolvedValue([]);

    render(
      <AuthProvider>
        <OpportunityWorkspace />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Read-only view:/)).toBeInTheDocument();
      expect(screen.getByText("Team A Opportunity")).toBeInTheDocument();
    });

    expect(screen.queryByRole("button", { name: "New Opportunity" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("Team A Opportunity"));

    await waitFor(() => {
      expect(screen.getByText("Source Lead:")).toBeInTheDocument();
    });
    expect(screen.queryByRole("button", { name: "Edit" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Archive" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Transition Stage")).not.toBeInTheDocument();
  });

  it("surfaces API validation errors when a stage transition fails in OpportunityWorkspace", async () => {
    const oppRow = {
      id: "opp-err",
      organization_id: "org-1",
      title: "Team A Opportunity",
      description: null,
      pipeline_id: "pipe-1",
      pipeline_name: "Standard Pipeline",
      stage_id: "st-1",
      stage_name: "Qualification",
      stage_category: "open",
      amount: null,
      currency_code: null,
      expected_close_date: null,
      lost_reason: null,
      closed_at: null,
      owner_membership_id: "mem-owner",
      assigned_team_id: null,
      account_id: null,
      contact_id: null,
      lead_id: null,
      status: "active",
      archived_at: null,
      created_by_user_id: "u-owner",
      created_at: "2026-12-10T00:00:00Z",
      updated_at: "2026-12-10T00:00:00Z",
      custom_fields: {},
    };
    vi.spyOn(matrixApiClient, "listOpportunities").mockResolvedValue({
      items: [oppRow],
      total: 1,
      limit: 10,
      offset: 0,
    });
    vi.spyOn(matrixApiClient, "getOpportunity").mockResolvedValue(oppRow);
    vi.spyOn(matrixApiClient, "listOpportunityHistory").mockResolvedValue([]);
    vi.spyOn(matrixApiClient, "transitionOpportunityStage").mockRejectedValue(
      new ApiClientError({
        status: 422,
        code: "VALIDATION_ERROR",
        message: "Stage 'Won / Completed' requires missing fields: amount.",
      })
    );

    render(
      <AuthProvider>
        <OpportunityWorkspace />
      </AuthProvider>
    );

    const oppButton = await screen.findByText("Team A Opportunity");
    fireEvent.click(oppButton);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Move Stage" })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: "Move Stage" }));

    await waitFor(() => {
      expect(
        screen.getByText("Stage 'Won / Completed' requires missing fields: amount.")
      ).toBeInTheDocument();
    });
  });
});
