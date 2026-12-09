"use client";

import Link from "next/link";
import * as React from "react";

import {
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components/feedback/state-panel";
import { Badge } from "@/components/primitives/badge";
import { Button } from "@/components/primitives/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/primitives/card";
import { Input } from "@/components/primitives/input";
import { Label } from "@/components/primitives/label";
import { Select } from "@/components/primitives/select";
import { useAuth } from "@/features/auth/auth-context";
import {
  buildCustomFieldDraft,
  type CustomFieldDraftMap,
  DynamicCustomFields,
  formatCustomFieldDisplay,
  serializeCustomFieldDraft,
} from "@/features/leads/dynamic-custom-fields";
import { ApiClientError, matrixApiClient } from "@/lib/api/client";
import type {
  CustomFieldDefinition,
  LeadHistoryEvent,
  LeadResponse,
  OrganizationMember,
  TeamResponse,
} from "@/types/api";

const PAGE_LIMIT = 10;
const LEAD_STATUS_OPTIONS = [
  "new",
  "contacted",
  "qualified",
  "unqualified",
  "disqualified",
] as const;

interface LeadFormState {
  first_name: string;
  last_name: string;
  display_name: string;
  company_name: string;
  email: string;
  phone: string;
  alternate_phone: string;
  website: string;
  industry: string;
  source: string;
  lead_status: string;
  description: string;
  owner_membership_id: string;
  assigned_team_id: string;
}

function emptyLeadForm(defaultOwnerId: string | null): LeadFormState {
  return {
    first_name: "",
    last_name: "",
    display_name: "",
    company_name: "",
    email: "",
    phone: "",
    alternate_phone: "",
    website: "",
    industry: "",
    source: "",
    lead_status: "new",
    description: "",
    owner_membership_id: defaultOwnerId ?? "",
    assigned_team_id: "",
  };
}

function formFromLead(lead: LeadResponse): LeadFormState {
  return {
    first_name: lead.first_name,
    last_name: lead.last_name ?? "",
    display_name: lead.display_name,
    company_name: lead.company_name ?? "",
    email: lead.email ?? "",
    phone: lead.phone ?? "",
    alternate_phone: lead.alternate_phone ?? "",
    website: lead.website ?? "",
    industry: lead.industry ?? "",
    source: lead.source ?? "",
    lead_status: lead.lead_status,
    description: lead.description ?? "",
    owner_membership_id: lead.owner_membership_id ?? "",
    assigned_team_id: lead.assigned_team_id ?? "",
  };
}

export function LeadWorkspace() {
  const { status, session, errorMessage } = useAuth();

  const activeOrgId = session?.active_organization_id ?? null;
  const activeMembership =
    session?.memberships.find((m) => m.organization_id === activeOrgId) ?? null;
  const permissions = React.useMemo(
    () => new Set(session?.active_permissions ?? []),
    [session?.active_permissions]
  );

  const canReadLeads = permissions.has("crm.records.read");
  const canWriteLeads = permissions.has("crm.records.write");
  const canAssignLeads = permissions.has("crm.records.assign");
  const canArchiveLeads = permissions.has("crm.records.archive");
  const canReadMembers = permissions.has("org.members.read");
  const canReadTeams = permissions.has("org.teams.read");
  const canReadFields = permissions.has("crm.fields.read");

  const [leads, setLeads] = React.useState<LeadResponse[]>([]);
  const [totalLeads, setTotalLeads] = React.useState(0);
  const [offset, setOffset] = React.useState(0);
  const [searchInput, setSearchInput] = React.useState("");
  const [appliedSearch, setAppliedSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState("active");
  const [leadStatusFilter, setLeadStatusFilter] = React.useState("");
  const [listLoading, setListLoading] = React.useState(false);

  const [members, setMembers] = React.useState<OrganizationMember[]>([]);
  const [teams, setTeams] = React.useState<TeamResponse[]>([]);
  const [customFieldDefs, setCustomFieldDefs] = React.useState<
    CustomFieldDefinition[]
  >([]);

  const [selectedLead, setSelectedLead] = React.useState<LeadResponse | null>(
    null
  );
  const [leadHistory, setLeadHistory] = React.useState<LeadHistoryEvent[]>([]);
  const [detailLoading, setDetailLoading] = React.useState(false);

  const [mode, setMode] = React.useState<"view" | "create" | "edit">("view");
  const [formState, setFormState] = React.useState<LeadFormState>(() =>
    emptyLeadForm(activeMembership?.membership_id ?? null)
  );
  const [customFieldDraft, setCustomFieldDraft] =
    React.useState<CustomFieldDraftMap>({});
  const [submitting, setSubmitting] = React.useState(false);
  const [confirmArchive, setConfirmArchive] = React.useState(false);
  const [actionError, setActionError] = React.useState<string | null>(null);

  const loadReferenceData = React.useCallback(async () => {
    if (!activeOrgId) {
      setMembers([]);
      setTeams([]);
      setCustomFieldDefs([]);
      return;
    }
    const [memberRows, teamRows, fieldRows] = await Promise.all([
      canReadMembers
        ? matrixApiClient.listOrganizationMembers(activeOrgId).catch(() => [])
        : Promise.resolve([]),
      canReadTeams
        ? matrixApiClient.listTeams(activeOrgId).catch(() => [])
        : Promise.resolve([]),
      canReadFields
        ? matrixApiClient
            .listCustomFieldDefinitions(activeOrgId, "lead", true)
            .catch(() => [])
        : Promise.resolve([]),
    ]);
    setMembers(memberRows);
    setTeams(teamRows);
    setCustomFieldDefs(fieldRows);
  }, [activeOrgId, canReadFields, canReadMembers, canReadTeams]);

  const loadLeads = React.useCallback(async () => {
    if (!activeOrgId || !canReadLeads) {
      setLeads([]);
      setTotalLeads(0);
      return;
    }
    setListLoading(true);
    setActionError(null);
    try {
      const response = await matrixApiClient.listLeads(activeOrgId, {
        status: statusFilter,
        lead_status: leadStatusFilter || undefined,
        search: appliedSearch || undefined,
        limit: PAGE_LIMIT,
        offset,
      });
      setLeads(response.items);
      setTotalLeads(response.total);
    } catch (err) {
      setLeads([]);
      if (err instanceof ApiClientError) {
        setActionError(err.message);
      } else {
        setActionError("Unable to load leads.");
      }
    } finally {
      setListLoading(false);
    }
  }, [
    activeOrgId,
    appliedSearch,
    canReadLeads,
    leadStatusFilter,
    offset,
    statusFilter,
  ]);

  React.useEffect(() => {
    setSelectedLead(null);
    setLeadHistory([]);
    setMode("view");
    setConfirmArchive(false);
    void loadReferenceData();
  }, [loadReferenceData]);

  React.useEffect(() => {
    void loadLeads();
  }, [loadLeads]);

  async function handleSelectLead(leadId: string) {
    if (!activeOrgId) return;
    setDetailLoading(true);
    setActionError(null);
    setConfirmArchive(false);
    setMode("view");
    try {
      const [detail, history] = await Promise.all([
        matrixApiClient.getLead(activeOrgId, leadId),
        matrixApiClient.listLeadHistory(activeOrgId, leadId),
      ]);
      setSelectedLead(detail);
      setLeadHistory(history);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setActionError(err.message);
      } else {
        setActionError("Unable to load lead details.");
      }
    } finally {
      setDetailLoading(false);
    }
  }

  function startCreate() {
    setActionError(null);
    setConfirmArchive(false);
    setFormState(emptyLeadForm(activeMembership?.membership_id ?? null));
    setCustomFieldDraft(buildCustomFieldDraft(customFieldDefs));
    setMode("create");
  }

  function startEdit() {
    if (!selectedLead) return;
    setActionError(null);
    setConfirmArchive(false);
    setFormState(formFromLead(selectedLead));
    setCustomFieldDraft(
      buildCustomFieldDraft(customFieldDefs, selectedLead.custom_fields)
    );
    setMode("edit");
  }

  async function handleSubmitForm(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeOrgId) return;
    setActionError(null);
    if (!formState.first_name.trim()) {
      setActionError("Lead first name is required.");
      return;
    }

    const serializedFields = serializeCustomFieldDraft(
      customFieldDefs,
      customFieldDraft,
      mode === "create"
    );

    setSubmitting(true);
    try {
      if (mode === "create") {
        const created = await matrixApiClient.createLead(activeOrgId, {
          first_name: formState.first_name.trim(),
          last_name: formState.last_name.trim() || null,
          display_name: formState.display_name.trim() || null,
          company_name: formState.company_name.trim() || null,
          email: formState.email.trim() || null,
          phone: formState.phone.trim() || null,
          alternate_phone: formState.alternate_phone.trim() || null,
          website: formState.website.trim() || null,
          industry: formState.industry.trim() || null,
          source: formState.source.trim() || null,
          lead_status: formState.lead_status,
          description: formState.description.trim() || null,
          ...(canAssignLeads
            ? {
                owner_membership_id: formState.owner_membership_id || null,
                assigned_team_id: formState.assigned_team_id || null,
              }
            : formState.assigned_team_id
              ? { assigned_team_id: formState.assigned_team_id }
              : {}),
          custom_fields: serializedFields,
        });
        setMode("view");
        setSelectedLead(created);
        const history = await matrixApiClient.listLeadHistory(
          activeOrgId,
          created.id
        );
        setLeadHistory(history);
        await loadLeads();
      } else if (mode === "edit" && selectedLead) {
        const updated = await matrixApiClient.updateLead(
          activeOrgId,
          selectedLead.id,
          {
            first_name: formState.first_name.trim(),
            last_name: formState.last_name.trim() || null,
            display_name: formState.display_name.trim() || null,
            company_name: formState.company_name.trim() || null,
            email: formState.email.trim() || null,
            phone: formState.phone.trim() || null,
            alternate_phone: formState.alternate_phone.trim() || null,
            website: formState.website.trim() || null,
            industry: formState.industry.trim() || null,
            source: formState.source.trim() || null,
            lead_status: formState.lead_status,
            description: formState.description.trim() || null,
            ...(canAssignLeads
              ? {
                  owner_membership_id: formState.owner_membership_id || null,
                  assigned_team_id: formState.assigned_team_id || null,
                }
              : {}),
            custom_fields: serializedFields,
          }
        );
        setMode("view");
        setSelectedLead(updated);
        const history = await matrixApiClient.listLeadHistory(
          activeOrgId,
          updated.id
        );
        setLeadHistory(history);
        await loadLeads();
      }
    } catch (err) {
      if (err instanceof ApiClientError) {
        setActionError(err.message);
      } else {
        setActionError("Unable to save lead.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleConfirmArchive() {
    if (!activeOrgId || !selectedLead) return;
    setActionError(null);
    setSubmitting(true);
    try {
      const archived = await matrixApiClient.archiveLead(
        activeOrgId,
        selectedLead.id
      );
      setSelectedLead(archived);
      setConfirmArchive(false);
      const history = await matrixApiClient.listLeadHistory(
        activeOrgId,
        archived.id
      );
      setLeadHistory(history);
      await loadLeads();
    } catch (err) {
      if (err instanceof ApiClientError) {
        setActionError(err.message);
      } else {
        setActionError("Unable to archive lead.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  if (status === "loading") {
    return (
      <LoadingState
        title="Loading session"
        description="Validating current authentication and tenant context..."
      />
    );
  }

  if (status === "unauthenticated" || status === "expired" || !session) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>
            {status === "expired" ? "Session Expired" : "Authentication Required"}
          </CardTitle>
          <CardDescription>
            {errorMessage ??
              "Sign in to access Leads within your organization workspace."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Link href="/sign-in">
            <Button>Sign in</Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  if (!activeOrgId || !activeMembership) {
    return (
      <EmptyState
        title="No Active Organization Selected"
        description="Select or create an organization in the main workspace before managing leads."
      />
    );
  }

  if (!canReadLeads) {
    return (
      <ErrorState
        title="Leads Access Restricted"
        description="Your current organization role does not include Lead read permissions."
      />
    );
  }

  const memberNameById = new Map(
    members.map((m) => [m.membership_id, `${m.full_name} (${m.role_code})`])
  );
  const teamNameById = new Map(teams.map((t) => [t.id, t.name]));
  const totalPages = Math.max(1, Math.ceil(totalLeads / PAGE_LIMIT));
  const currentPage = Math.floor(offset / PAGE_LIMIT) + 1;

  return (
    <div className="space-y-6">
      {actionError ? (
        <ErrorState title="Lead Action Error" description={actionError} />
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm text-muted-foreground">
            Organization:{" "}
            <span className="font-medium text-foreground">
              {activeMembership.organization_name}
            </span>{" "}
            · Role:{" "}
            <span className="font-medium text-foreground">
              {activeMembership.role_code}
            </span>
          </p>
        </div>
        {canWriteLeads ? (
          <Button onClick={startCreate} data-testid="new-lead-btn">
            New Lead
          </Button>
        ) : null}
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle>Leads ({totalLeads})</CardTitle>
            <CardDescription>
              Scoped by your organization role and team assignment.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form
              className="space-y-2"
              onSubmit={(e) => {
                e.preventDefault();
                setOffset(0);
                setAppliedSearch(searchInput.trim());
              }}
            >
              <div className="flex gap-2">
                <Input
                  aria-label="Search leads"
                  placeholder="Search name, company, email, phone"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                />
                <Button type="submit" variant="outline" size="sm">
                  Search
                </Button>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <Select
                  aria-label="Filter record status"
                  value={statusFilter}
                  onChange={(e) => {
                    setOffset(0);
                    setStatusFilter(e.target.value);
                  }}
                >
                  <option value="active">Active records</option>
                  <option value="archived">Archived records</option>
                  <option value="all">All records</option>
                </Select>
                <Select
                  aria-label="Filter lead status"
                  value={leadStatusFilter}
                  onChange={(e) => {
                    setOffset(0);
                    setLeadStatusFilter(e.target.value);
                  }}
                >
                  <option value="">All stages</option>
                  {LEAD_STATUS_OPTIONS.map((st) => (
                    <option key={st} value={st}>
                      {st}
                    </option>
                  ))}
                </Select>
              </div>
            </form>

            {listLoading ? (
              <LoadingState
                title="Loading leads"
                description="Fetching tenant-scoped leads..."
              />
            ) : leads.length === 0 ? (
              <EmptyState
                title="No Leads Found"
                description="No leads match your active filters or role scope."
              />
            ) : (
              <div className="divide-y divide-border rounded-lg border border-border">
                {leads.map((lead) => {
                  const isSelected = selectedLead?.id === lead.id;
                  return (
                    <button
                      key={lead.id}
                      type="button"
                      onClick={() => void handleSelectLead(lead.id)}
                      className={`w-full p-3 text-left transition-colors hover:bg-muted/40 ${
                        isSelected ? "bg-muted/60" : ""
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-medium">
                          {lead.display_name}
                        </span>
                        <div className="flex items-center gap-1">
                          <Badge variant="neutral">{lead.lead_status}</Badge>
                          {lead.status === "archived" ? (
                            <Badge variant="warning">archived</Badge>
                          ) : null}
                        </div>
                      </div>
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        {lead.company_name || lead.email || lead.phone || "No details"}
                        {lead.source ? ` · ${lead.source}` : ""}
                      </p>
                    </button>
                  );
                })}
              </div>
            )}

            <div className="flex items-center justify-between pt-2 text-xs text-muted-foreground">
              <span>
                Page {currentPage} of {totalPages}
              </span>
              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={offset === 0}
                  onClick={() => setOffset(Math.max(0, offset - PAGE_LIMIT))}
                >
                  Previous
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={offset + PAGE_LIMIT >= totalLeads}
                  onClick={() => setOffset(offset + PAGE_LIMIT)}
                >
                  Next
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="lg:col-span-7">
          {mode === "create" || mode === "edit" ? (
            <>
              <CardHeader>
                <CardTitle>
                  {mode === "create" ? "Create Lead" : "Edit Lead"}
                </CardTitle>
                <CardDescription>
                  Leads remain separate from Opportunities and are tenant-scoped.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form className="space-y-4" onSubmit={handleSubmitForm}>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="space-y-1">
                      <Label htmlFor="lead-first-name">First Name *</Label>
                      <Input
                        id="lead-first-name"
                        value={formState.first_name}
                        onChange={(e) =>
                          setFormState((s) => ({
                            ...s,
                            first_name: e.target.value,
                          }))
                        }
                        required
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="lead-last-name">Last Name</Label>
                      <Input
                        id="lead-last-name"
                        value={formState.last_name}
                        onChange={(e) =>
                          setFormState((s) => ({
                            ...s,
                            last_name: e.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="lead-display-name">Display Name</Label>
                      <Input
                        id="lead-display-name"
                        placeholder="Auto-derived if blank"
                        value={formState.display_name}
                        onChange={(e) =>
                          setFormState((s) => ({
                            ...s,
                            display_name: e.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="lead-company">Company / Organization</Label>
                      <Input
                        id="lead-company"
                        value={formState.company_name}
                        onChange={(e) =>
                          setFormState((s) => ({
                            ...s,
                            company_name: e.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="lead-email">Email</Label>
                      <Input
                        id="lead-email"
                        type="email"
                        value={formState.email}
                        onChange={(e) =>
                          setFormState((s) => ({ ...s, email: e.target.value }))
                        }
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="lead-phone">Phone</Label>
                      <Input
                        id="lead-phone"
                        value={formState.phone}
                        onChange={(e) =>
                          setFormState((s) => ({ ...s, phone: e.target.value }))
                        }
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="lead-alt-phone">Alternate Phone</Label>
                      <Input
                        id="lead-alt-phone"
                        value={formState.alternate_phone}
                        onChange={(e) =>
                          setFormState((s) => ({
                            ...s,
                            alternate_phone: e.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="lead-website">Website</Label>
                      <Input
                        id="lead-website"
                        type="url"
                        placeholder="https://example.com"
                        value={formState.website}
                        onChange={(e) =>
                          setFormState((s) => ({
                            ...s,
                            website: e.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="lead-industry">Industry</Label>
                      <Input
                        id="lead-industry"
                        value={formState.industry}
                        onChange={(e) =>
                          setFormState((s) => ({
                            ...s,
                            industry: e.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="lead-source">Lead Source</Label>
                      <Input
                        id="lead-source"
                        placeholder="inbound, referral, web..."
                        value={formState.source}
                        onChange={(e) =>
                          setFormState((s) => ({
                            ...s,
                            source: e.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="lead-status-select">Lead Status</Label>
                      <Select
                        id="lead-status-select"
                        value={formState.lead_status}
                        onChange={(e) =>
                          setFormState((s) => ({
                            ...s,
                            lead_status: e.target.value,
                          }))
                        }
                      >
                        {LEAD_STATUS_OPTIONS.map((st) => (
                          <option key={st} value={st}>
                            {st}
                          </option>
                        ))}
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="lead-team-select">Assigned Team</Label>
                      <Select
                        id="lead-team-select"
                        disabled={!canAssignLeads && mode === "edit"}
                        value={formState.assigned_team_id}
                        onChange={(e) =>
                          setFormState((s) => ({
                            ...s,
                            assigned_team_id: e.target.value,
                          }))
                        }
                      >
                        <option value="">Unassigned</option>
                        {teams.map((team) => (
                          <option key={team.id} value={team.id}>
                            {team.name}
                          </option>
                        ))}
                      </Select>
                    </div>
                    {canAssignLeads ? (
                      <div className="space-y-1 sm:col-span-2">
                        <Label htmlFor="lead-owner-select">Lead Owner</Label>
                        <Select
                          id="lead-owner-select"
                          value={formState.owner_membership_id}
                          onChange={(e) =>
                            setFormState((s) => ({
                              ...s,
                              owner_membership_id: e.target.value,
                            }))
                          }
                        >
                          <option value="">Unassigned</option>
                          {members
                            .filter((m) => m.status === "active")
                            .map((member) => (
                              <option
                                key={member.membership_id}
                                value={member.membership_id}
                              >
                                {member.full_name} ({member.role_code})
                              </option>
                            ))}
                        </Select>
                      </div>
                    ) : null}
                    <div className="space-y-1 sm:col-span-2">
                      <Label htmlFor="lead-description">Description</Label>
                      <textarea
                        id="lead-description"
                        rows={3}
                        value={formState.description}
                        onChange={(e) =>
                          setFormState((s) => ({
                            ...s,
                            description: e.target.value,
                          }))
                        }
                        className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      />
                    </div>
                  </div>

                  <DynamicCustomFields
                    definitions={customFieldDefs}
                    values={customFieldDraft}
                    onChange={(key, value) =>
                      setCustomFieldDraft((prev) => ({ ...prev, [key]: value }))
                    }
                    idPrefix={`lead-${mode}`}
                  />

                  <div className="flex gap-2">
                    <Button type="submit" disabled={submitting}>
                      {submitting
                        ? "Saving..."
                        : mode === "create"
                          ? "Create Lead"
                          : "Save Changes"}
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => setMode("view")}
                    >
                      Cancel
                    </Button>
                  </div>
                </form>
              </CardContent>
            </>
          ) : detailLoading ? (
            <CardContent className="pt-6">
              <LoadingState
                title="Loading lead detail"
                description="Fetching lead fields and history..."
              />
            </CardContent>
          ) : selectedLead ? (
            <>
              <CardHeader className="flex flex-row items-start justify-between gap-4">
                <div>
                  <CardTitle>{selectedLead.display_name}</CardTitle>
                  <CardDescription>
                    {selectedLead.company_name || "Individual Lead"} ·{" "}
                    {selectedLead.source
                      ? `Source: ${selectedLead.source}`
                      : "No source recorded"}
                  </CardDescription>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="neutral">{selectedLead.lead_status}</Badge>
                  <Badge
                    variant={
                      selectedLead.status === "active" ? "success" : "warning"
                    }
                  >
                    {selectedLead.status}
                  </Badge>
                  {canWriteLeads && selectedLead.status === "active" ? (
                    <Button variant="outline" size="sm" onClick={startEdit}>
                      Edit
                    </Button>
                  ) : null}
                  {canArchiveLeads && selectedLead.status === "active" ? (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setConfirmArchive(true)}
                    >
                      Archive
                    </Button>
                  ) : null}
                </div>
              </CardHeader>
              <CardContent className="space-y-5">
                {confirmArchive ? (
                  <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm">
                    <p className="font-medium text-amber-900">
                      Archive this lead? Historical custom fields and audit logs
                      will be preserved, and editing will be locked.
                    </p>
                    <div className="mt-2 flex gap-2">
                      <Button
                        size="sm"
                        disabled={submitting}
                        onClick={() => void handleConfirmArchive()}
                      >
                        {submitting ? "Archiving..." : "Confirm Archive"}
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => setConfirmArchive(false)}
                      >
                        Cancel
                      </Button>
                    </div>
                  </div>
                ) : null}

                <dl className="grid gap-3 text-sm sm:grid-cols-2">
                  <div>
                    <dt className="text-xs text-muted-foreground">Email</dt>
                    <dd>{selectedLead.email || "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Phone</dt>
                    <dd>{selectedLead.phone || "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">
                      Alternate Phone
                    </dt>
                    <dd>{selectedLead.alternate_phone || "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Website</dt>
                    <dd>{selectedLead.website || "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Industry</dt>
                    <dd>{selectedLead.industry || "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Owner</dt>
                    <dd>
                      {selectedLead.owner_membership_id
                        ? memberNameById.get(
                            selectedLead.owner_membership_id
                          ) ?? selectedLead.owner_membership_id
                        : "Unassigned"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">
                      Assigned Team
                    </dt>
                    <dd>
                      {selectedLead.assigned_team_id
                        ? teamNameById.get(selectedLead.assigned_team_id) ??
                          selectedLead.assigned_team_id
                        : "Unassigned"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Updated</dt>
                    <dd>{new Date(selectedLead.updated_at).toLocaleString()}</dd>
                  </div>
                </dl>

                {selectedLead.description ? (
                  <div className="text-sm">
                    <p className="text-xs text-muted-foreground">Description</p>
                    <p className="mt-1 whitespace-pre-wrap">
                      {selectedLead.description}
                    </p>
                  </div>
                ) : null}

                {Object.keys(selectedLead.custom_fields).length > 0 ? (
                  <div className="space-y-2 border-t border-border pt-3">
                    <p className="text-xs font-medium text-muted-foreground">
                      Custom Fields
                    </p>
                    <dl className="grid gap-2 text-sm sm:grid-cols-2">
                      {Object.entries(selectedLead.custom_fields).map(
                        ([key, val]) => {
                          const def = customFieldDefs.find(
                            (d) => d.field_key === key
                          );
                          return (
                            <div key={key}>
                              <dt className="text-xs text-muted-foreground">
                                {def ? def.label : key}
                                {def?.status === "archived"
                                  ? " (archived field)"
                                  : ""}
                              </dt>
                              <dd>{formatCustomFieldDisplay(val)}</dd>
                            </div>
                          );
                        }
                      )}
                    </dl>
                  </div>
                ) : null}

                <div className="space-y-2 border-t border-border pt-3">
                  <p className="text-xs font-medium text-muted-foreground">
                    Assignment &amp; Lifecycle History
                  </p>
                  {leadHistory.length === 0 ? (
                    <p className="text-xs text-muted-foreground">
                      No audit events recorded yet.
                    </p>
                  ) : (
                    <ul className="space-y-2 text-xs">
                      {leadHistory.map((ev) => (
                        <li
                          key={ev.id}
                          className="rounded-md border border-border bg-muted/20 p-2"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-medium">{ev.event_type}</span>
                            <span className="text-muted-foreground">
                              {new Date(ev.created_at).toLocaleString()}
                            </span>
                          </div>
                          {Object.keys(ev.metadata).length > 0 ? (
                            <p className="mt-1 text-muted-foreground">
                              {JSON.stringify(ev.metadata)}
                            </p>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </CardContent>
            </>
          ) : (
            <CardContent className="pt-6">
              <EmptyState
                title="Select a Lead"
                description="Choose a lead from the list or click New Lead to create one."
              />
            </CardContent>
          )}
        </Card>
      </div>
    </div>
  );
}
