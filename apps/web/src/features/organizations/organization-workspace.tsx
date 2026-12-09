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
import type { OrganizationMember } from "@/types/api";

export function OrganizationWorkspace() {
  const { status, session, errorMessage, reloadSession, logout } = useAuth();

  const [orgName, setOrgName] = React.useState("");
  const [industryKey, setIndustryKey] = React.useState("general");
  const [creatingOrg, setCreatingOrg] = React.useState(false);

  const [members, setMembers] = React.useState<OrganizationMember[]>([]);
  const [membersLoading, setMembersLoading] = React.useState(false);
  const [memberEmail, setMemberEmail] = React.useState("");
  const [memberRole, setMemberRole] = React.useState("employee");
  const [addingMember, setAddingMember] = React.useState(false);
  const [actionError, setActionError] = React.useState<string | null>(null);

  const activeOrgId = session?.active_organization_id ?? null;
  const activeMembership =
    session?.memberships.find((m) => m.organization_id === activeOrgId) ?? null;
  const canReadMembers =
    session?.active_permissions.includes("org.members.read") ?? false;
  const canManageMembers =
    session?.active_permissions.includes("org.members.manage") ?? false;

  const loadMembers = React.useCallback(async () => {
    if (!activeOrgId || !canReadMembers) {
      setMembers([]);
      return;
    }
    setMembersLoading(true);
    setActionError(null);
    try {
      const rows = await matrixApiClient.listOrganizationMembers(activeOrgId);
      setMembers(rows);
    } catch (err) {
      setMembers([]);
      if (err instanceof ApiClientError) {
        setActionError(err.message);
      }
    } finally {
      setMembersLoading(false);
    }
  }, [activeOrgId, canReadMembers]);

  React.useEffect(() => {
    // Clear previous org-scoped state whenever active organization changes.
    setMembers([]);
    void loadMembers();
  }, [loadMembers]);

  async function handleCreateOrganization(
    event: React.FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();
    setActionError(null);
    if (!orgName.trim()) {
      setActionError("Organization name is required.");
      return;
    }
    setCreatingOrg(true);
    try {
      const created = await matrixApiClient.createOrganization({
        name: orgName.trim(),
        industry_key: industryKey.trim() || "general",
      });
      await matrixApiClient.switchOrganization(created.id);
      setOrgName("");
      await reloadSession(created.id);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setActionError(err.message);
      } else {
        setActionError("Unable to create organization.");
      }
    } finally {
      setCreatingOrg(false);
    }
  }

  async function handleSwitchOrganization(nextOrgId: string) {
    setActionError(null);
    setMembers([]);
    try {
      await matrixApiClient.switchOrganization(nextOrgId);
      await reloadSession(nextOrgId);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setActionError(err.message);
      }
    }
  }

  async function handleAddMember(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeOrgId || !memberEmail.trim()) {
      return;
    }
    setActionError(null);
    setAddingMember(true);
    try {
      await matrixApiClient.addOrganizationMember(activeOrgId, {
        email: memberEmail.trim(),
        role_code: memberRole,
      });
      setMemberEmail("");
      await loadMembers();
    } catch (err) {
      if (err instanceof ApiClientError) {
        setActionError(err.message);
      }
    } finally {
      setAddingMember(false);
    }
  }

  async function handleUpdateMemberStatus(
    membershipId: string,
    nextStatus: string
  ) {
    if (!activeOrgId) {
      return;
    }
    setActionError(null);
    try {
      await matrixApiClient.updateOrganizationMember(activeOrgId, membershipId, {
        status: nextStatus,
      });
      await loadMembers();
    } catch (err) {
      if (err instanceof ApiClientError) {
        setActionError(err.message);
      }
    }
  }

  if (status === "loading") {
    return (
      <LoadingState
        title="Verifying session"
        description="Checking active MatriX authentication and tenant context..."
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
              "Sign in or register an account to access MatriX multi-tenant organizations."}
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          <Link href="/sign-in">
            <Button>Sign in</Button>
          </Link>
          <Link href="/register">
            <Button variant="outline">Create account</Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <CardTitle>{session.user.full_name}</CardTitle>
              {session.user.is_platform_super_admin ? (
                <Badge variant="warning">Platform Super Admin</Badge>
              ) : null}
            </div>
            <CardDescription>{session.user.email}</CardDescription>
          </div>
          <Button variant="outline" size="sm" onClick={() => void logout()}>
            Log out
          </Button>
        </CardHeader>
      </Card>

      {actionError ? (
        <ErrorState title="Action blocked" description={actionError} />
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Organizations</CardTitle>
            <CardDescription>
              Select an active organization context or create a new tenant.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {session.memberships.length > 0 ? (
              <div className="space-y-2">
                <Label htmlFor="org-switcher">Active organization</Label>
                <Select
                  id="org-switcher"
                  value={activeOrgId ?? ""}
                  onChange={(e) => void handleSwitchOrganization(e.target.value)}
                >
                  {session.memberships.map((m) => (
                    <option key={m.organization_id} value={m.organization_id}>
                      {m.organization_name} ({m.role_code} · {m.industry_key})
                    </option>
                  ))}
                </Select>
              </div>
            ) : (
              <EmptyState
                title="No Organization Memberships"
                description="Create your first organization below or ask an organization administrator to add your account."
              />
            )}

            <form
              className="space-y-3 border-t border-border pt-4"
              onSubmit={handleCreateOrganization}
            >
              <p className="text-sm font-medium">Create organization</p>
              <div className="space-y-2">
                <Label htmlFor="new-org-name">Organization name</Label>
                <Input
                  id="new-org-name"
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  placeholder="Acme Services Pvt Ltd"
                  required
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="new-org-industry">Industry key</Label>
                <Select
                  id="new-org-industry"
                  value={industryKey}
                  onChange={(e) => setIndustryKey(e.target.value)}
                >
                  <option value="general">General (Universal)</option>
                  <option value="professional_services">
                    Professional Services
                  </option>
                  <option value="real_estate">Real Estate</option>
                  <option value="education">Education</option>
                  <option value="financial_services">Financial Services</option>
                  <option value="healthcare">Healthcare</option>
                </Select>
              </div>
              <Button type="submit" size="sm" disabled={creatingOrg}>
                {creatingOrg ? "Creating..." : "Create organization"}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Active Tenant &amp; Memberships</CardTitle>
            <CardDescription>
              Server-enforced role and permission visibility for the active
              organization.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {activeMembership ? (
              <>
                <div className="rounded-lg border border-border p-3 text-sm space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-medium">
                      {activeMembership.organization_name}
                    </span>
                    <div className="flex items-center gap-2">
                      <Badge variant="success">
                        {activeMembership.role_code}
                      </Badge>
                      <Link href="/leads">
                        <Button variant="outline" size="sm">
                          Manage Leads
                        </Button>
                      </Link>
                    </div>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Industry: {activeMembership.industry_key} · Permissions:{" "}
                    {activeMembership.permissions.join(", ")}
                  </p>
                </div>

                {!canReadMembers ? (
                  <EmptyState
                    title="Member Directory Restricted"
                    description="Your current role does not include member-listing permissions."
                  />
                ) : membersLoading ? (
                  <LoadingState
                    title="Loading organization members"
                    description="Fetching scoped memberships..."
                  />
                ) : (
                  <div className="space-y-3">
                    <div className="divide-y divide-border rounded-lg border border-border">
                      {members.map((member) => (
                        <div
                          key={member.membership_id}
                          className="flex items-center justify-between gap-2 p-3 text-sm"
                        >
                          <div>
                            <p className="font-medium">{member.full_name}</p>
                            <p className="text-xs text-muted-foreground">
                              {member.email} · {member.role_code} ·{" "}
                              {member.status}
                            </p>
                          </div>
                          {canManageMembers &&
                          member.user_id !== session.user.id ? (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() =>
                                void handleUpdateMemberStatus(
                                  member.membership_id,
                                  member.status === "active"
                                    ? "suspended"
                                    : "active"
                                )
                              }
                            >
                              {member.status === "active"
                                ? "Suspend"
                                : "Activate"}
                            </Button>
                          ) : null}
                        </div>
                      ))}
                    </div>

                    {canManageMembers ? (
                      <form
                        className="space-y-2 border-t border-border pt-3"
                        onSubmit={handleAddMember}
                      >
                        <p className="text-xs font-medium text-muted-foreground">
                          Add registered member
                        </p>
                        <div className="flex flex-col gap-2 sm:flex-row">
                          <Input
                            type="email"
                            value={memberEmail}
                            onChange={(e) => setMemberEmail(e.target.value)}
                            placeholder="member@company.com"
                            required
                          />
                          <Select
                            aria-label="Member role"
                            value={memberRole}
                            onChange={(e) => setMemberRole(e.target.value)}
                            className="sm:w-36"
                          >
                            <option value="employee">employee</option>
                            <option value="manager">manager</option>
                            <option value="admin">admin</option>
                            {activeMembership.role_code === "owner" ? (
                              <option value="owner">owner</option>
                            ) : null}
                          </Select>
                          <Button
                            type="submit"
                            size="sm"
                            disabled={addingMember}
                          >
                            {addingMember ? "Adding..." : "Add"}
                          </Button>
                        </div>
                      </form>
                    ) : null}
                  </div>
                )}
              </>
            ) : (
              <EmptyState
                title="No Active Organization Selected"
                description="Select or create an organization to view scoped tenant details."
              />
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
