"use client";

import { AppShell } from "@/components/layout/app-shell";
import { ErrorState } from "@/components/feedback/state-panel";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <AppShell>
      <ErrorState
        title="Application Shell Error"
        description={
          error.message || "An unexpected error occurred in the MatriX shell."
        }
        actionLabel="Reload View"
        onAction={reset}
      />
    </AppShell>
  );
}

