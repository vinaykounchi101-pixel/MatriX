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
import { ApiClientError, matrixApiClient } from "@/lib/api/client";
import type {
  CustomFieldDefinition,
  PipelineResponse,
  PipelineStageResponse,
} from "@/types/api";

const CORE_REQUIRED_FIELD_OPTIONS = [
  "amount",
  "currency_code",
  "expected_close_date",
  "account_id",
  "contact_id",
  "lead_id",
  "description",
] as const;

export function PipelineWorkspace() {
  const { status, session } = useAuth();
  const authLoading = status === "loading";
  const user = session?.user ?? null;
  const orgId = session?.active_organization_id ?? null;
  const permissions = React.useMemo(
    () => new Set(session?.active_permissions ?? []),
    [session?.active_permissions]
  );

  const canRead = permissions.has("crm.pipelines.read");
  const canManage = permissions.has("crm.pipelines.manage");
  const canReadFields = permissions.has("crm.fields.read");

  const [pipelines, setPipelines] = React.useState<PipelineResponse[]>([]);
  const [oppFieldDefs, setOppFieldDefs] = React.useState<CustomFieldDefinition[]>([]);
  const [includeArchived, setIncludeArchived] = React.useState(false);
  const [selectedId, setSelectedId] = React.useState<string | null>(null);
  const [confirmArchiveId, setConfirmArchiveId] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [banner, setBanner] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  // Create pipeline state
  const [newPipelineName, setNewPipelineName] = React.useState("");
  const [newPipelineDesc, setNewPipelineDesc] = React.useState("");
  const [newPipelineDefault, setNewPipelineDefault] = React.useState(false);

  // Edit pipeline state
  const [editPipelineName, setEditPipelineName] = React.useState("");
  const [editPipelineDesc, setEditPipelineDesc] = React.useState("");

  // Add stage state
  const [stageName, setStageName] = React.useState("");
  const [stageCategory, setStageCategory] = React.useState<"open" | "won" | "lost">("open");
  const [stageReqFields, setStageReqFields] = React.useState<string[]>([]);
  const [stageRequiresLostReason, setStageRequiresLostReason] = React.useState(false);

  // Inline stage edit state
  const [editingStageId, setEditingStageId] = React.useState<string | null>(null);
  const [editingStageName, setEditingStageName] = React.useState("");
  const [editingStageCategory, setEditingStageCategory] = React.useState<"open" | "won" | "lost">("open");
  const [editingStageReqFields, setEditingStageReqFields] = React.useState<string[]>([]);
  const [editingStageRequiresLostReason, setEditingStageRequiresLostReason] = React.useState(false);

  const loadPipelines = React.useCallback(async () => {
    if (!orgId || !canRead) return;
    setLoading(true);
    setError(null);
    try {
      const [items, defs] = await Promise.all([
        matrixApiClient.listPipelines(orgId, includeArchived),
        canReadFields
          ? matrixApiClient.listCustomFieldDefinitions(orgId, "opportunity", false)
          : Promise.resolve([]),
      ]);
      setPipelines(items);
      setOppFieldDefs(defs);
      if (items.length > 0 && !items.some((p) => p.id === selectedId)) {
        setSelectedId(items[0].id);
      }
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to load pipelines."
      );
    } finally {
      setLoading(false);
    }
  }, [orgId, canRead, canReadFields, includeArchived, selectedId]);

  React.useEffect(() => {
    void loadPipelines();
  }, [loadPipelines]);

  const selectedPipeline =
    pipelines.find((p) => p.id === selectedId) ?? pipelines[0] ?? null;

  React.useEffect(() => {
    if (selectedPipeline) {
      setEditPipelineName(selectedPipeline.name);
      setEditPipelineDesc(selectedPipeline.description ?? "");
    }
  }, [selectedPipeline]);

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
            Sign in and select an active organization to configure CRM pipelines.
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
        description="Select or create an organization in the main workspace before managing pipelines."
      />
    );
  }

  if (!canRead) {
    return (
      <ErrorState
        title="Access denied"
        description="Your current role lacks 'crm.pipelines.read' permission."
      />
    );
  }

  async function handleCreatePipeline(e: React.FormEvent) {
    e.preventDefault();
    if (!orgId || !canManage) return;
    if (!newPipelineName.trim()) {
      setError("Pipeline name is required.");
      return;
    }
    setSubmitting(true);
    setError(null);
    setBanner(null);
    try {
      const created = await matrixApiClient.createPipeline(orgId, {
        name: newPipelineName.trim(),
        description: newPipelineDesc.trim() || null,
        is_default: newPipelineDefault,
      });
      setNewPipelineName("");
      setNewPipelineDesc("");
      setNewPipelineDefault(false);
      setSelectedId(created.id);
      setBanner(`Pipeline "${created.name}" created with starter stages.`);
      await loadPipelines();
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to create pipeline."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleUpdatePipeline(e: React.FormEvent) {
    e.preventDefault();
    if (!orgId || !selectedPipeline || !canManage) return;
    setSubmitting(true);
    setError(null);
    setBanner(null);
    try {
      const updated = await matrixApiClient.updatePipeline(
        orgId,
        selectedPipeline.id,
        {
          name: editPipelineName.trim(),
          description: editPipelineDesc.trim() || null,
        }
      );
      setBanner(`Pipeline "${updated.name}" updated.`);
      await loadPipelines();
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to update pipeline."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSetDefault(pipelineId: string) {
    if (!orgId || !canManage) return;
    setSubmitting(true);
    setError(null);
    try {
      const updated = await matrixApiClient.updatePipeline(orgId, pipelineId, {
        is_default: true,
      });
      setBanner(`"${updated.name}" is now the active default pipeline.`);
      await loadPipelines();
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to set default pipeline."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleArchivePipeline(pipelineId: string) {
    if (!orgId || !canManage) return;
    setSubmitting(true);
    setError(null);
    try {
      await matrixApiClient.archivePipeline(orgId, pipelineId);
      setConfirmArchiveId(null);
      setBanner("Pipeline archived.");
      await loadPipelines();
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to archive pipeline."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleAddStage(e: React.FormEvent) {
    e.preventDefault();
    if (!orgId || !selectedPipeline || !canManage) return;
    if (!stageName.trim()) {
      setError("Stage name is required.");
      return;
    }
    setSubmitting(true);
    setError(null);
    setBanner(null);
    try {
      await matrixApiClient.createPipelineStage(orgId, selectedPipeline.id, {
        name: stageName.trim(),
        stage_category: stageCategory,
        required_fields: stageReqFields,
        requires_lost_reason: stageRequiresLostReason,
      });
      setStageName("");
      setStageCategory("open");
      setStageReqFields([]);
      setStageRequiresLostReason(false);
      setBanner("Stage added to pipeline.");
      await loadPipelines();
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to create stage."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSaveStageEdit(stage: PipelineStageResponse) {
    if (!orgId || !selectedPipeline || !canManage || !editingStageName.trim()) return;
    setSubmitting(true);
    setError(null);
    try {
      await matrixApiClient.updatePipelineStage(
        orgId,
        selectedPipeline.id,
        stage.id,
        {
          name: editingStageName.trim(),
          stage_category: editingStageCategory,
          required_fields: editingStageReqFields,
          requires_lost_reason: editingStageRequiresLostReason,
        }
      );
      setEditingStageId(null);
      setBanner(`Stage "${editingStageName.trim()}" updated.`);
      await loadPipelines();
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to update stage."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleMoveStage(stageId: string, direction: -1 | 1) {
    if (!orgId || !selectedPipeline || !canManage) return;
    const activeIds = selectedPipeline.stages
      .filter((s) => s.is_active)
      .map((s) => s.id);
    const idx = activeIds.indexOf(stageId);
    const targetIdx = idx + direction;
    if (idx < 0 || targetIdx < 0 || targetIdx >= activeIds.length) return;
    const nextIds = [...activeIds];
    [nextIds[idx], nextIds[targetIdx]] = [nextIds[targetIdx], nextIds[idx]];
    setSubmitting(true);
    setError(null);
    try {
      await matrixApiClient.reorderPipelineStages(orgId, selectedPipeline.id, nextIds);
      setBanner("Stage order updated.");
      await loadPipelines();
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to reorder stages."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleToggleStageActive(stage: PipelineStageResponse) {
    if (!orgId || !selectedPipeline || !canManage) return;
    setSubmitting(true);
    setError(null);
    try {
      if (stage.is_active) {
        await matrixApiClient.deactivatePipelineStage(
          orgId,
          selectedPipeline.id,
          stage.id
        );
        setBanner(`Stage "${stage.name}" deactivated.`);
      } else {
        await matrixApiClient.reactivatePipelineStage(
          orgId,
          selectedPipeline.id,
          stage.id
        );
        setBanner(`Stage "${stage.name}" reactivated.`);
      }
      await loadPipelines();
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to update stage state."
      );
    } finally {
      setSubmitting(false);
    }
  }

  const availableRequiredFieldOptions = [
    ...CORE_REQUIRED_FIELD_OPTIONS.map((k) => ({ key: k, label: k })),
    ...oppFieldDefs
      .filter((d) => d.status === "active")
      .map((d) => ({
        key: `custom_fields.${d.field_key}`,
        label: `${d.label} (custom_fields.${d.field_key})`,
      })),
  ];

  const toggleReqField = (fieldKey: string) => {
    setStageReqFields((prev) =>
      prev.includes(fieldKey)
        ? prev.filter((k) => k !== fieldKey)
        : [...prev, fieldKey]
    );
  };

  const toggleEditingReqField = (fieldKey: string) => {
    setEditingStageReqFields((prev) =>
      prev.includes(fieldKey)
        ? prev.filter((k) => k !== fieldKey)
        : [...prev, fieldKey]
    );
  };

  return (
    <div className="space-y-6">
      {!canManage ? (
        <div className="rounded-lg border border-border bg-muted/40 px-4 py-3 text-xs text-muted-foreground">
          Read-only view: only organization Owners and Admins (crm.pipelines.manage) can create, edit, reorder, or archive pipelines and stages.
        </div>
      ) : null}

      {banner ? (
        <div className="rounded-lg border border-border bg-card px-4 py-3 text-sm">
          {banner}
        </div>
      ) : null}
      {error ? (
        <ErrorState title="Pipeline action failed" description={error} />
      ) : null}

      <div className="grid gap-6 lg:grid-cols-[320px_1fr]">
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between gap-2">
                <CardTitle>Pipelines</CardTitle>
                <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <input
                    type="checkbox"
                    checked={includeArchived}
                    onChange={(e) => setIncludeArchived(e.target.checked)}
                  />
                  Show archived
                </label>
              </div>
              <CardDescription>
                Select a pipeline to inspect or configure its ordered stages.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {loading ? (
                <LoadingState
                  title="Loading pipelines"
                  description="Fetching configurable organization pipelines..."
                />
              ) : null}
              {!loading && pipelines.length === 0 ? (
                <EmptyState
                  title="No pipelines found"
                  description="No pipelines match the current filter."
                />
              ) : null}
              {pipelines.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setSelectedId(p.id)}
                  className={`w-full rounded-lg border p-3 text-left transition-colors ${
                    selectedPipeline?.id === p.id
                      ? "border-primary bg-muted/40"
                      : "border-border hover:bg-muted/30"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium">{p.name}</span>
                    <div className="flex gap-1">
                      {p.is_default ? <Badge variant="success">Default</Badge> : null}
                      {p.status === "archived" ? (
                        <Badge variant="neutral">Archived</Badge>
                      ) : null}
                    </div>
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {p.stages.filter((s) => s.is_active).length} active stages
                  </p>
                </button>
              ))}
            </CardContent>
          </Card>

          {canManage ? (
            <Card>
              <CardHeader>
                <CardTitle>New Pipeline</CardTitle>
                <CardDescription>
                  Create a configurable multi-stage track for this organization.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form className="space-y-3" onSubmit={handleCreatePipeline}>
                  <div className="space-y-1">
                    <Label htmlFor="new-pipe-name">Pipeline Name *</Label>
                    <Input
                      id="new-pipe-name"
                      value={newPipelineName}
                      onChange={(e) => setNewPipelineName(e.target.value)}
                      placeholder="e.g. Service Onboarding"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="new-pipe-desc">Description</Label>
                    <Input
                      id="new-pipe-desc"
                      value={newPipelineDesc}
                      onChange={(e) => setNewPipelineDesc(e.target.value)}
                    />
                  </div>
                  <label className="flex items-center gap-2 text-xs">
                    <input
                      type="checkbox"
                      checked={newPipelineDefault}
                      onChange={(e) => setNewPipelineDefault(e.target.checked)}
                    />
                    Make default pipeline
                  </label>
                  <Button type="submit" disabled={submitting}>
                    Create Pipeline
                  </Button>
                </form>
              </CardContent>
            </Card>
          ) : null}
        </div>

        <div className="space-y-6">
          {selectedPipeline ? (
            <>
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <CardTitle>{selectedPipeline.name}</CardTitle>
                      <CardDescription>
                        {selectedPipeline.description ?? "No description set."}
                      </CardDescription>
                    </div>
                    {canManage && selectedPipeline.status === "active" ? (
                      <div className="flex flex-wrap gap-2">
                        {!selectedPipeline.is_default ? (
                          <>
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={submitting}
                              onClick={() => handleSetDefault(selectedPipeline.id)}
                            >
                              Set Default
                            </Button>
                            {confirmArchiveId === selectedPipeline.id ? (
                              <div className="flex gap-1.5">
                                <Button
                                  variant="outline"
                                  size="sm"
                                  disabled={submitting}
                                  onClick={() => handleArchivePipeline(selectedPipeline.id)}
                                >
                                  Confirm Archive
                                </Button>
                                <Button
                                  variant="outline"
                                  size="sm"
                                  onClick={() => setConfirmArchiveId(null)}
                                >
                                  Cancel
                                </Button>
                              </div>
                            ) : (
                              <Button
                                variant="outline"
                                size="sm"
                                disabled={submitting}
                                onClick={() => setConfirmArchiveId(selectedPipeline.id)}
                              >
                                Archive
                              </Button>
                            )}
                          </>
                        ) : null}
                      </div>
                    ) : null}
                  </div>
                </CardHeader>
                {canManage && selectedPipeline.status === "active" ? (
                  <CardContent>
                    <form
                      className="flex flex-wrap items-end gap-3"
                      onSubmit={handleUpdatePipeline}
                    >
                      <div className="min-w-[200px] flex-1 space-y-1">
                        <Label htmlFor="edit-pipe-name">Rename Pipeline</Label>
                        <Input
                          id="edit-pipe-name"
                          value={editPipelineName}
                          onChange={(e) => setEditPipelineName(e.target.value)}
                        />
                      </div>
                      <div className="min-w-[220px] flex-1 space-y-1">
                        <Label htmlFor="edit-pipe-desc">Description</Label>
                        <Input
                          id="edit-pipe-desc"
                          value={editPipelineDesc}
                          onChange={(e) => setEditPipelineDesc(e.target.value)}
                        />
                      </div>
                      <Button type="submit" size="sm" disabled={submitting}>
                        Save Details
                      </Button>
                    </form>
                  </CardContent>
                ) : null}
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Pipeline Stages</CardTitle>
                  <CardDescription>
                    Stage IDs stay stable across renames and reordering so existing
                    opportunities retain their historical context.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  {(() => {
                    const activeStages = selectedPipeline.stages.filter((s) => s.is_active);
                    return selectedPipeline.stages.map((st) => {
                      const activeIdx = activeStages.findIndex((s) => s.id === st.id);
                      return (
                        <div
                          key={st.id}
                          className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border p-3"
                        >
                          <div className="min-w-0 flex-1 space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="text-xs font-mono text-muted-foreground">
                                #{st.display_order}
                              </span>
                              {editingStageId === st.id ? (
                                <div className="w-full space-y-2 rounded-md border border-border bg-muted/20 p-3">
                                  <div className="grid gap-2 sm:grid-cols-2">
                                    <Input
                                      aria-label="Edit stage name"
                                      value={editingStageName}
                                      onChange={(e) => setEditingStageName(e.target.value)}
                                      className="h-8"
                                    />
                                    <Select
                                      aria-label="Edit stage category"
                                      value={editingStageCategory}
                                      onChange={(e) =>
                                        setEditingStageCategory(
                                          e.target.value as "open" | "won" | "lost"
                                        )
                                      }
                                      className="h-8"
                                    >
                                      <option value="open">Open</option>
                                      <option value="won">Won / Completed</option>
                                      <option value="lost">Lost / Closed</option>
                                    </Select>
                                  </div>
                                  <div className="flex flex-wrap gap-3 text-xs">
                                    {availableRequiredFieldOptions.map((opt) => (
                                      <label key={opt.key} className="flex items-center gap-1.5">
                                        <input
                                          type="checkbox"
                                          checked={editingStageReqFields.includes(opt.key)}
                                          onChange={() => toggleEditingReqField(opt.key)}
                                        />
                                        {opt.label}
                                      </label>
                                    ))}
                                  </div>
                                  <label className="flex items-center gap-2 text-xs">
                                    <input
                                      type="checkbox"
                                      checked={editingStageRequiresLostReason}
                                      onChange={(e) =>
                                        setEditingStageRequiresLostReason(e.target.checked)
                                      }
                                    />
                                    Require lost_reason when moving into this stage
                                  </label>
                                  <div className="flex items-center gap-2">
                                    <Button
                                      type="button"
                                      size="sm"
                                      disabled={submitting}
                                      onClick={() => handleSaveStageEdit(st)}
                                    >
                                      Save
                                    </Button>
                                    <Button
                                      type="button"
                                      variant="outline"
                                      size="sm"
                                      onClick={() => setEditingStageId(null)}
                                    >
                                      Cancel
                                    </Button>
                                  </div>
                                </div>
                              ) : (
                                <span className="text-sm font-medium">{st.name}</span>
                              )}
                              <Badge
                                variant={
                                  st.stage_category === "won"
                                    ? "success"
                                    : st.stage_category === "lost"
                                      ? "warning"
                                      : "neutral"
                                }
                              >
                                {st.stage_category}
                              </Badge>
                              {!st.is_active ? (
                                <Badge variant="neutral">Inactive</Badge>
                              ) : null}
                              {st.requires_lost_reason ? (
                                <Badge variant="warning">Lost reason required</Badge>
                              ) : null}
                            </div>
                            {st.required_fields.length > 0 ? (
                              <p className="text-xs text-muted-foreground">
                                Required fields: {st.required_fields.join(", ")}
                              </p>
                            ) : null}
                          </div>

                          {canManage && selectedPipeline.status === "active" ? (
                            <div className="flex flex-wrap gap-1.5">
                              {st.is_active ? (
                                <>
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    disabled={submitting || activeIdx <= 0}
                                    onClick={() => handleMoveStage(st.id, -1)}
                                  >
                                    Up
                                  </Button>
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    disabled={
                                      submitting ||
                                      activeIdx === -1 ||
                                      activeIdx >= activeStages.length - 1
                                    }
                                    onClick={() => handleMoveStage(st.id, 1)}
                                  >
                                    Down
                                  </Button>
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={() => {
                                      setEditingStageId(st.id);
                                      setEditingStageName(st.name);
                                      setEditingStageCategory(
                                        st.stage_category as "open" | "won" | "lost"
                                      );
                                      setEditingStageReqFields(st.required_fields);
                                      setEditingStageRequiresLostReason(
                                        st.requires_lost_reason
                                      );
                                    }}
                                  >
                                    Edit Stage
                                  </Button>
                                </>
                              ) : null}
                              <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                disabled={submitting}
                                onClick={() => handleToggleStageActive(st)}
                              >
                                {st.is_active ? "Deactivate" : "Reactivate"}
                              </Button>
                            </div>
                          ) : null}
                        </div>
                      );
                    });
                  })()}

                  {canManage && selectedPipeline.status === "active" ? (
                    <form
                      className="space-y-3 rounded-lg border border-dashed border-border p-4"
                      onSubmit={handleAddStage}
                    >
                      <h3 className="text-sm font-medium">Add New Stage</h3>
                      <div className="grid gap-3 sm:grid-cols-2">
                        <div className="space-y-1">
                          <Label htmlFor="stage-name">Stage Name *</Label>
                          <Input
                            id="stage-name"
                            value={stageName}
                            onChange={(e) => setStageName(e.target.value)}
                            placeholder="e.g. Legal Review"
                          />
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor="stage-category">Outcome Category</Label>
                          <Select
                            id="stage-category"
                            value={stageCategory}
                            onChange={(e) =>
                              setStageCategory(
                                e.target.value as "open" | "won" | "lost"
                              )
                            }
                          >
                            <option value="open">Open</option>
                            <option value="won">Won / Completed</option>
                            <option value="lost">Lost / Closed</option>
                          </Select>
                        </div>
                      </div>
                      <div className="space-y-1.5">
                        <span className="text-xs font-medium text-muted-foreground">
                          Required fields before entering this stage:
                        </span>
                        <div className="flex flex-wrap gap-3 text-xs">
                          {availableRequiredFieldOptions.map((opt) => (
                            <label key={opt.key} className="flex items-center gap-1.5">
                              <input
                                type="checkbox"
                                checked={stageReqFields.includes(opt.key)}
                                onChange={() => toggleReqField(opt.key)}
                              />
                              {opt.label}
                            </label>
                          ))}
                        </div>
                      </div>
                      <label className="flex items-center gap-2 text-xs">
                        <input
                          type="checkbox"
                          checked={stageRequiresLostReason}
                          onChange={(e) =>
                            setStageRequiresLostReason(e.target.checked)
                          }
                        />
                        Require lost_reason when moving into this stage
                      </label>
                      <Button type="submit" size="sm" disabled={submitting}>
                        Add Stage
                      </Button>
                    </form>
                  ) : null}
                </CardContent>
              </Card>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
