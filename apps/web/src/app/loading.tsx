import { AppShell } from "@/components/layout/app-shell";
import { LoadingState } from "@/components/feedback/state-panel";

export default function Loading() {
  return (
    <AppShell>
      <LoadingState
        title="Loading MatriX workspace"
        description="Preparing the application shell..."
      />
    </AppShell>
  );
}

