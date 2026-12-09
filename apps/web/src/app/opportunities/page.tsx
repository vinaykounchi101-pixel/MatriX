import { AppShell } from "@/components/layout/app-shell";
import { OpportunityWorkspace } from "@/features/opportunities/opportunity-workspace";
import { getWebEnvConfig } from "@/lib/config/env";

export default function OpportunitiesPage() {
  const { appName } = getWebEnvConfig();

  return (
    <AppShell appName={appName} badgeText="CRM Slice 3">
      <div className="space-y-6">
        <section className="space-y-2">
          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
            Opportunity Management
          </h1>
          <p className="max-w-2xl text-sm text-muted-foreground">
            Track opportunities across configurable pipeline stages with
            permission-checked ownership, custom fields, and validated stage
            transitions.
          </p>
        </section>

        <OpportunityWorkspace />
      </div>
    </AppShell>
  );
}
