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
  AccountSummaryItem,
  ContactSummaryItem,
  CustomFieldDefinition,
  LeadResponse,
  OpportunityHistoryEvent,
  OpportunityResponse,
  OrganizationMember,
  PipelineResponse,
  TeamResponse,
} from "@/types/api";

const PAGE_LIMIT = 10;

interface OpportunityFormState {
  title: string;
  description: string;
  pipeline_id: string;
  stage_id: string;
  amount: string;
  currency_code: string;
  expected_close_date: string;
  lost_reason: string;
  owner_membership_id: string;
  assigned_team_id: string;
  account_id: string;
  contact_id: string;
  lead_id: string;
}

function emptyOpportunityForm(
  defaultOwnerId: string | null,
  defaultPipeline: PipelineResponse | null
): OpportunityFormState {
  const firstActiveStage =
    defaultPipeline?.stages.find((s) => s.is_active) ?? null;
  return {
    title: "",
    description: "",
    pipeline_id: defaultPipeline?.id ?? "",
    stage_id: firstActiveStage?.id ?? "",
    amount: "",
    currency_code: "",
    expected_close_date: "",
    lost_reason: "",
    owner_membership_id: defaultOwnerId ?? "",
    assigned_team_id: "",
    account_id: "",
    contact_id: "",
    lead_id: "",
  };
}

export function OpportunityWorkspace() {
  const { status, session } = useAuth();
  const authLoading = status === "loading";
  const user = session?.user ?? null;
  const orgId = session?.active_organization_id ?? null;
  const permissions = React.useMemo(
    () => new Set(session?.active_permissions ?? []),
    [session?.active_permissions]
  );

  const canRead = permissions.has("crm.records.read");
  const canWrite = permissions.has("crm.records.write");
  const canAssign = permissions.has("crm.records.assign");
  const canArchive = permissions.has("crm.records.archive");
  const canReadMembers = permissions.has("org.members.read");
  const canReadOrgScope = permissions.has("crm.scope.org");

  const activeMembership = session?.memberships.find(
    (m) => m.organization_id === orgId
  );
  const activeMembershipId = activeMembership?.membership_id ?? null;

  const [opportunities, setOpportunities] = React.useState<OpportunityResponse[]>([]);
  const [total, setTotal] = React.useState(0);
  const [offset, setOffset] = React.useState(0);
  const [search, setSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState<"active" | "archived" | "all">("active");
  const [pipelineFilter, setPipelineFilter] = React.useState("");

  const [pipelines, setPipelines] = React.useState<PipelineResponse[]>([]);
  const [members, setMembers] = React.useState<OrganizationMember[]>([]);
  const [teams, setTeams] = React.useState<TeamResponse[]>([]);
  const [accounts, setAccounts] = React.useState<AccountSummaryItem[]>([]);
  const [contacts, setContacts] = React.useState<ContactSummaryItem[]>([]);
  const [leads, setLeads] = React.useState<LeadResponse[]>([]);
  const [fieldDefs, setFieldDefs] = React.useState<CustomFieldDefinition[]>([]);

  const [selectedOpp, setSelectedOpp] = React.useState<OpportunityResponse | null>(null);
  const [history, setHistory] = React.useState<OpportunityHistoryEvent[]>([]);
  const [mode, setMode] = React.useState<"idle" | "create" | "edit">("idle");
  const [form, setForm] = React.useState<OpportunityFormState>(() =>
    emptyOpportunityForm(null, null)
  );
  const [cfDraft, setCfDraft] = React.useState<CustomFieldDraftMap>({});
  const [confirmArchive, setConfirmArchive] = React.useState(false);

  // Stage transition state
  const [transitionStageId, setTransitionStageId] = React.useState("");
  const [transitionLostReason, setTransitionLostReason] = React.useState("");

  const [loading, setLoading] = React.useState(false);
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [banner, setBanner] = React.useState<string | null>(null);

  const loadReferenceData = React.useCallback(async () => {
    if (!orgId || !canRead) return;
    try {
      const [pipeList, defList, teamList] = await Promise.all([
        matrixApiClient.listPipelines(orgId, false),
        matrixApiClient.listCustomFieldDefinitions(orgId, "opportunity", true),
        matrixApiClient.listTeams(orgId),
      ]);
      setPipelines(pipeList);
      setFieldDefs(defList);
      setTeams(teamList.filter((t) => t.status === "active"));

      const optionalLookups = await Promise.allSettled([
        canReadMembers ? matrixApiClient.listOrganizationMembers(orgId) : Promise.resolve([]),
        canReadOrgScope || canWrite ? matrixApiClient.listAccounts(orgId, { limit: 100 }) : Promise.resolve({ items: [], total: 0, limit: 100, offset: 0 }),
        canReadOrgScope || canWrite ? matrixApiClient.listContacts(orgId, { limit: 100 }) : Promise.resolve({ items: [], total: 0, limit: 100, offset: 0 }),
        canWrite ? matrixApiClient.listLeads(orgId, { status: "active", limit: 100 }) : Promise.resolve({ items: [], total: 0, limit: 100, offset: 0 }),
      ]);
      if (optionalLookups[0].status === "fulfilled") {
        setMembers(optionalLookups[0].value);
      }
      if (optionalLookups[1].status === "fulfilled") {
        setAccounts(optionalLookups[1].value.items);
      }
      if (optionalLookups[2].status === "fulfilled") {
        setContacts(optionalLookups[2].value.items);
      }
      if (optionalLookups[3].status === "fulfilled") {
        setLeads(optionalLookups[3].value.items);
      }
    } catch {
      // Errors surfaced when primary opportunity queries fail
    }
  }, [orgId, canRead, canReadMembers, canReadOrgScope, canWrite]);

  const loadOpportunities = React.useCallback(async () => {
    if (!orgId || !canRead) return;
    setLoading(true);
    setError(null);
    try {
      const res = await matrixApiClient.listOpportunities(orgId, {
        status: statusFilter,
        pipeline_id: pipelineFilter || undefined,
        search: search.trim() || undefined,
        limit: PAGE_LIMIT,
        offset,
      });
      setOpportunities(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to load opportunities."
      );
    } finally {
      setLoading(false);
    }
  }, [orgId, canRead, statusFilter, pipelineFilter, search, offset]);

  const loadDetail = React.useCallback(
    async (opportunityId: string) => {
      if (!orgId || !canRead) return;
      try {
        const [detail, events] = await Promise.all([
          matrixApiClient.getOpportunity(orgId, opportunityId),
          matrixApiClient.listOpportunityHistory(orgId, opportunityId),
        ]);
        setSelectedOpp(detail);
        setHistory(events);
        setTransitionStageId(detail.stage_id);
        setTransitionLostReason(detail.lost_reason ?? "");
        setConfirmArchive(false);
      } catch (err) {
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Failed to load opportunity details."
        );
      }
    },
    [orgId, canRead]
  );

  React.useEffect(() => {
    void loadReferenceData();
  }, [loadReferenceData]);

  React.useEffect(() => {
    void loadOpportunities();
  }, [loadOpportunities]);

  if (authLoading) {
    return (
      <LoadingState
        title="Loading workspace"
        description="Checking active workspace session..."
      />
    );
  }

  if (!user) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Sign in required</CardTitle>
          <CardDescription>
            Sign in and select an active organization to manage opportunities.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Link href="/sign-in" className="text-sm font-medium underline">
            Go to sign in
          </Link>
        </CardContent>
      </Card>
    );
  }

  if (!orgId) {
    return (
      <EmptyState
        title="No active organization selected"
        description="Select or create an organization in the main workspace first."
      />
    );
  }

  if (!canRead) {
    return (
      <ErrorState
        title="Access denied"
        description="Your current role lacks 'crm.records.read' permission."
      />
    );
  }

  const defaultPipeline =
    pipelines.find((p) => p.is_default) ?? pipelines[0] ?? null;

  const activeDefs = fieldDefs.filter((d) => d.status === "active");
  const selectedPipelineForForm =
    pipelines.find((p) => p.id === form.pipeline_id) ?? defaultPipeline;
  const activeStagesForForm = (selectedPipelineForForm?.stages ?? []).filter(
    (s) => s.is_active || s.id === form.stage_id
  );

  const selectedOppPipeline = selectedOpp
    ? pipelines.find((p) => p.id === selectedOpp.pipeline_id) ?? null
    : null;
  const transitionStages = (selectedOppPipeline?.stages ?? []).filter(
    (s) => s.is_active
  );
  const targetTransitionStage =
    transitionStages.find((s) => s.id === transitionStageId) ?? null;

  function openCreate() {
    setMode("create");
    setError(null);
    setBanner(null);
    setForm(emptyOpportunityForm(activeMembershipId, defaultPipeline));
    setCfDraft(buildCustomFieldDraft(activeDefs, {}));
  }

  function openEdit(opp: OpportunityResponse) {
    setMode("edit");
    setError(null);
    setBanner(null);
    setForm({
      title: opp.title,
      description: opp.description ?? "",
      pipeline_id: opp.pipeline_id,
      stage_id: opp.stage_id,
      amount: opp.amount ?? "",
      currency_code: opp.currency_code ?? "",
      expected_close_date: opp.expected_close_date ?? "",
      lost_reason: opp.lost_reason ?? "",
      owner_membership_id: opp.owner_membership_id ?? "",
      assigned_team_id: opp.assigned_team_id ?? "",
      account_id: opp.account_id ?? "",
      contact_id: opp.contact_id ?? "",
      lead_id: opp.lead_id ?? "",
    });
    setCfDraft(buildCustomFieldDraft(activeDefs, opp.custom_fields));
  }

  async function handleSaveOpportunity(e: React.FormEvent) {
    e.preventDefault();
    if (!orgId || !canWrite) return;
    if (!form.title.trim()) {
      setError("Opportunity title is required.");
      return;
    }
    setSubmitting(true);
    setError(null);
    setBanner(null);
    try {
      const cfPayload = serializeCustomFieldDraft(
        activeDefs,
        cfDraft,
        mode === "edit"
      );
      const basePayload = {
        title: form.title.trim(),
        description: form.description.trim() || null,
        pipeline_id: form.pipeline_id || null,
        stage_id: form.stage_id || null,
        amount: form.amount.trim() || null,
        currency_code: form.currency_code.trim().toUpperCase() || null,
        expected_close_date: form.expected_close_date || null,
        lost_reason: form.lost_reason.trim() || null,
        account_id: form.account_id || null,
        contact_id: form.contact_id || null,
        lead_id: form.lead_id || null,
        custom_fields: cfPayload,
        ...(canAssign
          ? {
              owner_membership_id: form.owner_membership_id || null,
              assigned_team_id: form.assigned_team_id || null,
            }
          : {}),
      };

      const saved =
        mode === "create"
          ? await matrixApiClient.createOpportunity(orgId, basePayload)
          : selectedOpp
            ? await matrixApiClient.updateOpportunity(
                orgId,
                selectedOpp.id,
                basePayload
              )
            : null;
      if (saved) {
        setMode("idle");
        setBanner(
          mode === "create"
            ? `Opportunity "${saved.title}" created.`
            : `Opportunity "${saved.title}" updated.`
        );
        await loadOpportunities();
        await loadDetail(saved.id);
      }
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to save opportunity."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleTransitionStage(e: React.FormEvent) {
    e.preventDefault();
    if (!orgId || !selectedOpp || !canWrite || !transitionStageId) return;
    setSubmitting(true);
    setError(null);
    setBanner(null);
    try {
      const updated = await matrixApiClient.transitionOpportunityStage(
        orgId,
        selectedOpp.id,
        {
          stage_id: transitionStageId,
          lost_reason: transitionLostReason.trim() || null,
        }
      );
      setBanner(`Opportunity moved to "${updated.stage_name ?? "selected stage"}".`);
      await loadOpportunities();
      await loadDetail(updated.id);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Stage transition validation failed."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleArchive() {
    if (!orgId || !selectedOpp || !canArchive) return;
    setSubmitting(true);
    setError(null);
    try {
      const archived = await matrixApiClient.archiveOpportunity(
        orgId,
        selectedOpp.id
      );
      setBanner(`Opportunity "${archived.title}" archived.`);
      setConfirmArchive(false);
      await loadOpportunities();
      await loadDetail(archived.id);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to archive opportunity."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      {!canWrite ? (
        <div className="rounded-lg border border-border bg-muted/40 px-4 py-3 text-xs text-muted-foreground">
          Read-only view: your current role can view permitted opportunities and stage history but cannot create, update, transition, or archive opportunities.
        </div>
      ) : null}

      {banner ? (
        <div className="rounded-lg border border-border bg-card px-4 py-3 text-sm">
          {banner}
        </div>
      ) : null}
      {error ? <ErrorState title="Opportunity error" description={error} /> : null}

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle>Opportunities</CardTitle>
              <CardDescription>
                {total} visible {total === 1 ? "opportunity" : "opportunities"}
              </CardDescription>
            </div>
            {canWrite ? (
              <Button onClick={openCreate}>New Opportunity</Button>
            ) : null}
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-4">
            <Input
              aria-label="Search opportunities"
              placeholder="Search title or notes..."
              value={search}
              onChange={(e) => {
                setOffset(0);
                setSearch(e.target.value);
              }}
            />
            <Select
              aria-label="Filter by pipeline"
              value={pipelineFilter}
              onChange={(e) => {
                setOffset(0);
                setPipelineFilter(e.target.value);
              }}
            >
              <option value="">All pipelines</option>
              {pipelines.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
            <Select
              aria-label="Filter by lifecycle status"
              value={statusFilter}
              onChange={(e) => {
                setOffset(0);
                setStatusFilter(e.target.value as "active" | "archived" | "all");
              }}
            >
              <option value="active">Active</option>
              <option value="archived">Archived</option>
              <option value="all">All</option>
            </Select>
            <div className="flex items-center justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={offset === 0}
                onClick={() => setOffset(Math.max(0, offset - PAGE_LIMIT))}
              >
                Prev
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={offset + PAGE_LIMIT >= total}
                onClick={() => setOffset(offset + PAGE_LIMIT)}
              >
                Next
              </Button>
            </div>
          </div>

          {loading ? (
            <LoadingState
              title="Loading opportunities"
              description="Fetching permitted opportunities..."
            />
          ) : null}
          {!loading && opportunities.length === 0 ? (
            <EmptyState
              title="No matching opportunities"
              description="Adjust your filters or create a new opportunity within your permitted pipeline scope."
            />
          ) : null}

          <div className="space-y-2">
            {opportunities.map((opp) => (
              <button
                key={opp.id}
                type="button"
                onClick={() => {
                  setMode("idle");
                  void loadDetail(opp.id);
                }}
                className={`w-full rounded-lg border p-3 text-left transition-colors ${
                  selectedOpp?.id === opp.id
                    ? "border-primary bg-muted/40"
                    : "border-border hover:bg-muted/30"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-medium">{opp.title}</p>
                    <p className="text-xs text-muted-foreground">
                      {opp.pipeline_name ?? "Pipeline"} · {opp.stage_name ?? "Stage"}
                      {opp.amount
                        ? ` · ${opp.currency_code ?? ""} ${opp.amount}`.trim()
                        : ""}
                    </p>
                  </div>
                  <div className="flex gap-1.5">
                    <Badge
                      variant={
                        opp.stage_category === "won"
                          ? "success"
                          : opp.stage_category === "lost"
                            ? "warning"
                            : "neutral"
                      }
                    >
                      {opp.stage_name ?? opp.stage_category ?? "open"}
                    </Badge>
                    {opp.status === "archived" ? (
                      <Badge variant="neutral">Archived</Badge>
                    ) : null}
                  </div>
                </div>
              </button>
            ))}
          </div>
        </CardContent>
      </Card>

      {mode !== "idle" && canWrite ? (
        <Card>
          <CardHeader>
            <CardTitle>
              {mode === "create" ? "Create Opportunity" : "Edit Opportunity"}
            </CardTitle>
            <CardDescription>
              Associate pipelines, stages, related CRM entities, and custom fields.
              Linking a Lead never triggers lead conversion.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form className="space-y-4" onSubmit={handleSaveOpportunity}>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1 sm:col-span-2">
                  <Label htmlFor="opp-title">Title *</Label>
                  <Input
                    id="opp-title"
                    value={form.title}
                    onChange={(e) => setForm({ ...form, title: e.target.value })}
                    placeholder="e.g. Regional Contract Expansion"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="opp-pipeline">Pipeline</Label>
                  <Select
                    id="opp-pipeline"
                    value={form.pipeline_id}
                    onChange={(e) => {
                      const nextPipe =
                        pipelines.find((p) => p.id === e.target.value) ?? null;
                      const firstStage =
                        nextPipe?.stages.find((s) => s.is_active)?.id ?? "";
                      setForm({
                        ...form,
                        pipeline_id: e.target.value,
                        stage_id: firstStage,
                      });
                    }}
                  >
                    {pipelines.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="opp-stage">Stage</Label>
                  <Select
                    id="opp-stage"
                    value={form.stage_id}
                    onChange={(e) => setForm({ ...form, stage_id: e.target.value })}
                  >
                      {activeStagesForForm.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name} ({s.stage_category}
                          {!s.is_active ? ", inactive" : ""})
                        </option>
                      ))}
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="opp-amount">Amount</Label>
                  <Input
                    id="opp-amount"
                    value={form.amount}
                    onChange={(e) => setForm({ ...form, amount: e.target.value })}
                    placeholder="25000.00"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="opp-currency">Currency (3-letter)</Label>
                  <Input
                    id="opp-currency"
                    maxLength={3}
                    value={form.currency_code}
                    onChange={(e) =>
                      setForm({ ...form, currency_code: e.target.value })
                    }
                    placeholder="USD"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="opp-close-date">Expected Close Date</Label>
                  <Input
                    id="opp-close-date"
                    type="date"
                    value={form.expected_close_date}
                    onChange={(e) =>
                      setForm({ ...form, expected_close_date: e.target.value })
                    }
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="opp-lost-reason">Lost Reason (if applicable)</Label>
                  <Input
                    id="opp-lost-reason"
                    value={form.lost_reason}
                    onChange={(e) =>
                      setForm({ ...form, lost_reason: e.target.value })
                    }
                  />
                </div>

                {accounts.length > 0 ? (
                  <div className="space-y-1">
                    <Label htmlFor="opp-account">Account</Label>
                    <Select
                      id="opp-account"
                      value={form.account_id}
                      onChange={(e) =>
                        setForm({ ...form, account_id: e.target.value })
                      }
                    >
                      <option value="">None</option>
                      {accounts.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.name}
                        </option>
                      ))}
                    </Select>
                  </div>
                ) : null}

                {contacts.length > 0 ? (
                  <div className="space-y-1">
                    <Label htmlFor="opp-contact">Contact</Label>
                    <Select
                      id="opp-contact"
                      value={form.contact_id}
                      onChange={(e) =>
                        setForm({ ...form, contact_id: e.target.value })
                      }
                    >
                      <option value="">None</option>
                      {contacts.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.display_name}
                        </option>
                      ))}
                    </Select>
                  </div>
                ) : null}

                {leads.length > 0 ? (
                  <div className="space-y-1">
                    <Label htmlFor="opp-lead">Source Lead (No Auto-Conversion)</Label>
                    <Select
                      id="opp-lead"
                      value={form.lead_id}
                      onChange={(e) =>
                        setForm({ ...form, lead_id: e.target.value })
                      }
                    >
                      <option value="">None</option>
                      {leads.map((l) => (
                        <option key={l.id} value={l.id}>
                          {l.display_name}
                        </option>
                      ))}
                    </Select>
                  </div>
                ) : null}

                {canAssign ? (
                  <>
                    <div className="space-y-1">
                      <Label htmlFor="opp-owner">Owner</Label>
                      <Select
                        id="opp-owner"
                        value={form.owner_membership_id}
                        onChange={(e) =>
                          setForm({
                            ...form,
                            owner_membership_id: e.target.value,
                          })
                        }
                      >
                        <option value="">Unassigned</option>
                        {members
                          .filter((m) => m.status === "active")
                          .map((m) => (
                            <option key={m.membership_id} value={m.membership_id}>
                              {m.full_name} ({m.role_code})
                            </option>
                          ))}
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="opp-team">Assigned Team</Label>
                      <Select
                        id="opp-team"
                        value={form.assigned_team_id}
                        onChange={(e) =>
                          setForm({ ...form, assigned_team_id: e.target.value })
                        }
                      >
                        <option value="">No team</option>
                        {teams.map((t) => (
                          <option key={t.id} value={t.id}>
                            {t.name}
                          </option>
                        ))}
                      </Select>
                    </div>
                  </>
                ) : null}
              </div>

              <div className="space-y-1">
                <Label htmlFor="opp-desc">Description</Label>
                <Input
                  id="opp-desc"
                  value={form.description}
                  onChange={(e) =>
                    setForm({ ...form, description: e.target.value })
                  }
                />
              </div>

              <DynamicCustomFields
                definitions={activeDefs}
                values={cfDraft}
                idPrefix="opp"
                onChange={(fieldKey, value) =>
                  setCfDraft((prev) => ({ ...prev, [fieldKey]: value }))
                }
              />

              <div className="flex gap-2">
                <Button type="submit" disabled={submitting}>
                  {mode === "create" ? "Create Opportunity" : "Save Changes"}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setMode("idle")}
                >
                  Cancel
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {selectedOpp ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <CardTitle>{selectedOpp.title}</CardTitle>
                  <CardDescription>
                    {selectedOpp.pipeline_name} · {selectedOpp.stage_name}
                  </CardDescription>
                </div>
                <div className="flex gap-2">
                  {canWrite && selectedOpp.status === "active" ? (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => openEdit(selectedOpp)}
                    >
                      Edit
                    </Button>
                  ) : null}
                  {canArchive && selectedOpp.status === "active" ? (
                    confirmArchive ? (
                      <div className="flex gap-1.5">
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={submitting}
                          onClick={handleArchive}
                        >
                          Confirm Archive
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => setConfirmArchive(false)}
                        >
                          Cancel
                        </Button>
                      </div>
                    ) : (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => setConfirmArchive(true)}
                      >
                        Archive
                      </Button>
                    )
                  ) : null}
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div>
                  <span className="text-muted-foreground">Amount:</span>{" "}
                  {selectedOpp.amount
                    ? `${selectedOpp.currency_code ?? ""} ${selectedOpp.amount}`.trim()
                    : "Not set"}
                </div>
                <div>
                  <span className="text-muted-foreground">Expected Close:</span>{" "}
                  {selectedOpp.expected_close_date ?? "Not set"}
                </div>
                <div>
                  <span className="text-muted-foreground">Status:</span>{" "}
                  {selectedOpp.status}
                </div>
                <div>
                  <span className="text-muted-foreground">Lost Reason:</span>{" "}
                  {selectedOpp.lost_reason ?? "—"}
                </div>
                <div>
                  <span className="text-muted-foreground">Owner:</span>{" "}
                  {selectedOpp.owner_membership_id
                    ? members.find((m) => m.membership_id === selectedOpp.owner_membership_id)
                        ?.full_name ?? selectedOpp.owner_membership_id
                    : "Unassigned"}
                </div>
                <div>
                  <span className="text-muted-foreground">Assigned Team:</span>{" "}
                  {selectedOpp.assigned_team_id
                    ? teams.find((t) => t.id === selectedOpp.assigned_team_id)?.name ??
                      selectedOpp.assigned_team_id
                    : "None"}
                </div>
                <div>
                  <span className="text-muted-foreground">Account:</span>{" "}
                  {selectedOpp.account_id
                    ? accounts.find((a) => a.id === selectedOpp.account_id)?.name ??
                      selectedOpp.account_id
                    : "None"}
                </div>
                <div>
                  <span className="text-muted-foreground">Contact:</span>{" "}
                  {selectedOpp.contact_id
                    ? contacts.find((c) => c.id === selectedOpp.contact_id)
                        ?.display_name ?? selectedOpp.contact_id
                    : "None"}
                </div>
                <div className="col-span-2">
                  <span className="text-muted-foreground">Source Lead:</span>{" "}
                  {selectedOpp.lead_id
                    ? leads.find((l) => l.id === selectedOpp.lead_id)?.display_name ??
                      selectedOpp.lead_id
                    : "None"}
                </div>
              </div>

              {selectedOpp.description ? (
                <p className="text-xs text-muted-foreground">
                  {selectedOpp.description}
                </p>
              ) : null}

              {Object.keys(selectedOpp.custom_fields).length > 0 ? (
                <div className="space-y-1 border-t border-border pt-3">
                  <p className="text-xs font-medium">Custom Fields</p>
                  <div className="grid gap-1.5 text-xs">
                    {Object.entries(selectedOpp.custom_fields).map(([key, val]) => (
                      <div key={key} className="flex justify-between gap-2">
                        <span className="text-muted-foreground">{key}:</span>
                        <span>{formatCustomFieldDisplay(val)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              ) : null}

              {canWrite && selectedOpp.status === "active" ? (
                <form
                  className="space-y-3 border-t border-border pt-3"
                  onSubmit={handleTransitionStage}
                >
                  <Label htmlFor="transition-stage">Transition Stage</Label>
                  <div className="flex flex-wrap gap-2">
                    <Select
                      id="transition-stage"
                      value={transitionStageId}
                      onChange={(e) => setTransitionStageId(e.target.value)}
                    >
                      {transitionStages.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name} ({s.stage_category})
                        </option>
                      ))}
                    </Select>
                    <Button type="submit" size="sm" disabled={submitting}>
                      Move Stage
                    </Button>
                  </div>
                  {targetTransitionStage?.required_fields.length ? (
                    <p className="text-xs text-muted-foreground">
                      Stage requires:{" "}
                      {targetTransitionStage.required_fields.join(", ")}
                    </p>
                  ) : null}
                  {targetTransitionStage?.requires_lost_reason ? (
                    <div className="space-y-1">
                      <Label htmlFor="transition-lost-reason">
                        Lost Reason *
                      </Label>
                      <Input
                        id="transition-lost-reason"
                        value={transitionLostReason}
                        onChange={(e) => setTransitionLostReason(e.target.value)}
                        placeholder="Enter reason required by this stage"
                      />
                    </div>
                  ) : null}
                </form>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Stage &amp; Lifecycle History</CardTitle>
              <CardDescription>
                Chronological audit events preserving historical stage names.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {history.length === 0 ? (
                <EmptyState
                  title="No history events yet"
                  description="Lifecycle and stage transition events will appear here."
                />
              ) : (
                history.map((ev) => (
                  <div
                    key={ev.id}
                    className="rounded-lg border border-border p-3 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium">{ev.event_type}</span>
                      <span className="text-muted-foreground">
                        {ev.created_at}
                      </span>
                    </div>
                    {ev.metadata.new_stage_name ? (
                      <p className="mt-1 text-muted-foreground">
                        Stage:{" "}
                        {String(ev.metadata.previous_stage_name ?? "—")} →{" "}
                        {String(ev.metadata.new_stage_name)}
                      </p>
                    ) : null}
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
