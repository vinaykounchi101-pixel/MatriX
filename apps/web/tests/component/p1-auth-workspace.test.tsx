import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "@/features/auth/auth-context";
import { OrganizationWorkspace } from "@/features/organizations/organization-workspace";
import { ApiClientError, matrixApiClient } from "@/lib/api/client";

describe("P1 AuthProvider and OrganizationWorkspace", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows authentication prompt when unauthenticated", async () => {
    vi.spyOn(matrixApiClient, "getCurrentUser").mockRejectedValue(
      new ApiClientError({
        code: "AUTHENTICATION_REQUIRED",
        message: "Authentication credentials are required.",
        status: 401,
      })
    );

    render(
      <AuthProvider>
        <OrganizationWorkspace />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Authentication Required")).toBeInTheDocument();
    });
    expect(screen.getByText("Sign in")).toBeInTheDocument();
    expect(screen.getByText("Create account")).toBeInTheDocument();
  });

  it("attempts refresh on TOKEN_EXPIRED and displays expired state if refresh fails", async () => {
    vi.spyOn(matrixApiClient, "getCurrentUser").mockRejectedValue(
      new ApiClientError({
        code: "TOKEN_EXPIRED",
        message: "Access token has expired.",
        status: 401,
      })
    );
    const refreshSpy = vi
      .spyOn(matrixApiClient, "refreshSession")
      .mockRejectedValue(
        new ApiClientError({
          code: "REFRESH_TOKEN_EXPIRED",
          message: "Refresh token has expired.",
          status: 401,
        })
      );

    render(
      <AuthProvider>
        <OrganizationWorkspace />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Session Expired")).toBeInTheDocument();
    });
    expect(refreshSpy).toHaveBeenCalledTimes(1);
  });

  it("attempts silent refresh on AUTHENTICATION_REQUIRED when matrix_csrf_token cookie exists", async () => {
    document.cookie = "matrix_csrf_token=csrf-present; path=/";
    const getUserSpy = vi
      .spyOn(matrixApiClient, "getCurrentUser")
      .mockRejectedValueOnce(
        new ApiClientError({
          code: "AUTHENTICATION_REQUIRED",
          message: "Authentication credentials are required.",
          status: 401,
        })
      )
      .mockResolvedValueOnce({
        user: {
          id: "u2",
          email: "refreshed@example.com",
          full_name: "Refreshed User",
          is_active: true,
          is_platform_super_admin: false,
          created_at: "2026-12-09T00:00:00Z",
        },
        active_organization_id: null,
        active_role_code: null,
        active_permissions: [],
        memberships: [],
      });
    const refreshSpy = vi
      .spyOn(matrixApiClient, "refreshSession")
      .mockResolvedValue({
        user: {
          id: "u2",
          email: "refreshed@example.com",
          full_name: "Refreshed User",
          is_active: true,
          is_platform_super_admin: false,
          created_at: "2026-12-09T00:00:00Z",
        },
        token_type: "bearer",
        active_organization_id: null,
      });

    render(
      <AuthProvider>
        <OrganizationWorkspace />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Refreshed User")).toBeInTheDocument();
    });
    expect(refreshSpy).toHaveBeenCalledTimes(1);
    expect(getUserSpy).toHaveBeenCalledTimes(2);
    document.cookie = "matrix_csrf_token=; max-age=0; path=/";
  });

  it("renders authenticated workspace, memberships, and handles logout", async () => {
    vi.spyOn(matrixApiClient, "getCurrentUser").mockResolvedValue({
      user: {
        id: "u1",
        email: "owner@example.com",
        full_name: "Priya Sharma",
        is_active: true,
        is_platform_super_admin: false,
        created_at: "2026-12-09T00:00:00Z",
      },
      active_organization_id: "org-1",
      active_role_code: "owner",
      active_permissions: [
        "org.read",
        "org.update",
        "org.members.read",
        "org.members.manage",
      ],
      memberships: [
        {
          membership_id: "m-1",
          organization_id: "org-1",
          organization_name: "Acme Services",
          organization_slug: "acme-services",
          industry_key: "professional_services",
          organization_status: "active",
          role_code: "owner",
          membership_status: "active",
          permissions: [
            "org.read",
            "org.update",
            "org.members.read",
            "org.members.manage",
          ],
        },
      ],
    });
    vi.spyOn(matrixApiClient, "listOrganizationMembers").mockResolvedValue([
      {
        membership_id: "m-1",
        organization_id: "org-1",
        user_id: "u1",
        email: "owner@example.com",
        full_name: "Priya Sharma",
        role_code: "owner",
        status: "active",
        created_at: "2026-12-09T00:00:00Z",
      },
    ]);
    const logoutSpy = vi
      .spyOn(matrixApiClient, "logout")
      .mockResolvedValue({ status: "logged_out" });

    render(
      <AuthProvider>
        <OrganizationWorkspace />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Priya Sharma")).toBeInTheDocument();
      expect(screen.getByText("Acme Services")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("Log out"));
    await waitFor(() => {
      expect(logoutSpy).toHaveBeenCalledTimes(1);
      expect(screen.getByText("Authentication Required")).toBeInTheDocument();
    });
  });
});
