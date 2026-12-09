"use client";

import * as React from "react";
import { RefreshCw } from "lucide-react";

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
import { ApiClientError, matrixApiClient } from "@/lib/api/client";
import type { HealthResponse, ReadinessResponse } from "@/types/api";

type ProbePhase = "loading" | "connected" | "error";

export function BackendStatusPanel() {
  const [phase, setPhase] = React.useState<ProbePhase>("loading");
  const [health, setHealth] = React.useState<HealthResponse | null>(null);
  const [readiness, setReadiness] = React.useState<ReadinessResponse | null>(
    null
  );
  const [readinessWarning, setReadinessWarning] = React.useState<string | null>(
    null
  );
  const [errorMessage, setErrorMessage] = React.useState<string>("");

  const checkBackend = React.useCallback(async () => {
    setPhase("loading");
    setErrorMessage("");
    setReadinessWarning(null);
    setReadiness(null);

    try {
      const healthPayload = await matrixApiClient.getHealth(true);
      setHealth(healthPayload);

      try {
        const readinessPayload = await matrixApiClient.getReadiness();
        setReadiness(readinessPayload);
      } catch (readyErr) {
        if (readyErr instanceof ApiClientError) {
          setReadinessWarning(`${readyErr.code}: ${readyErr.message}`);
        } else {
          setReadinessWarning("Database readiness check did not succeed.");
        }
      }

      setPhase("connected");
    } catch (err) {
      setHealth(null);
      if (err instanceof ApiClientError) {
        setErrorMessage(
          err.correlationId
            ? `${err.message} (Correlation ID: ${err.correlationId})`
            : err.message
        );
      } else {
        setErrorMessage("Unexpected error checking backend connectivity.");
      }
      setPhase("error");
    }
  }, []);

  React.useEffect(() => {
    void checkBackend();
  }, [checkBackend]);

  if (phase === "loading") {
    return <LoadingState />;
  }

  if (phase === "error") {
    return (
      <ErrorState
        title="Backend API Unavailable"
        description={errorMessage}
        actionLabel="Retry Check"
        onAction={() => void checkBackend()}
      />
    );
  }

  if (!health) {
    return (
      <EmptyState
        title="No Status Data"
        description="Backend connectivity check returned no response payload."
      />
    );
  }

  return (
    <Card>
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <CardTitle>Backend Connectivity</CardTitle>
          <CardDescription>
            Live status retrieved through the centralized MatriX API client.
          </CardDescription>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => void checkBackend()}
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </Button>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-lg border border-border p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-muted-foreground">
                API Liveness
              </span>
              <Badge variant="success">{health.status.toUpperCase()}</Badge>
            </div>
            <p className="mt-2 text-sm font-medium">{health.service}</p>
            <p className="text-xs text-muted-foreground">
              Environment: {health.environment} · API:{" "}
              {health.api_version ?? "v1"}
            </p>
          </div>

          <div className="rounded-lg border border-border p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-muted-foreground">
                PostgreSQL Readiness
              </span>
              {readiness ? (
                <Badge variant="success">{readiness.database}</Badge>
              ) : (
                <Badge variant="warning">unavailable</Badge>
              )}
            </div>
            <p className="mt-2 text-sm font-medium">
              {readiness ? "Database reachable" : "Database not ready"}
            </p>
            <p className="text-xs text-muted-foreground">
              {readinessWarning ??
                "Verified via FastAPI /api/v1/ready endpoint."}
            </p>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

