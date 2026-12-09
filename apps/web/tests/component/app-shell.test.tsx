import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AppShell } from "@/components/layout/app-shell";
import { BackendStatusPanel } from "@/components/layout/backend-status-panel";
import { matrixApiClient } from "@/lib/api/client";

describe("AppShell", () => {
  it("renders MatriX shell header, badge, and children", () => {
    render(
      <AppShell appName="MatriX">
        <div>Shell Child Content</div>
      </AppShell>
    );

    expect(screen.getByText("MatriX")).toBeInTheDocument();
    expect(screen.getByText("P0 Foundation Shell")).toBeInTheDocument();
    expect(screen.getByText("Shell Child Content")).toBeInTheDocument();
  });
});

describe("BackendStatusPanel", () => {
  it("renders connected health and readiness state", async () => {
    vi.spyOn(matrixApiClient, "getHealth").mockResolvedValue({
      status: "ok",
      service: "MatriX API",
      environment: "development",
      timestamp: "2026-12-09T12:00:00Z",
      api_version: "v1",
    });
    vi.spyOn(matrixApiClient, "getReadiness").mockResolvedValue({
      status: "ready",
      database: "connected",
      timestamp: "2026-12-09T12:00:00Z",
    });

    render(<BackendStatusPanel />);

    await waitFor(() => {
      expect(screen.getByText("Backend Connectivity")).toBeInTheDocument();
    });
    expect(screen.getByText("MatriX API")).toBeInTheDocument();
    expect(screen.getByText("Database reachable")).toBeInTheDocument();

    vi.restoreAllMocks();
  });
});

