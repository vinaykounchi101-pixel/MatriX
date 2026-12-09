import { AppShell } from "@/components/layout/app-shell";
import { LeadWorkspace } from "@/features/leads/lead-workspace";
import { getWebEnvConfig } from "@/lib/config/env";

export default function LeadsPage() {
  const { appName } = getWebEnvConfig();

  return (
    <AppShell appName={appName} badgeText="CRM Slice 2">
      <div className="space-y-6">
        <section className="space-y-2">
          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
            Lead Management
          </h1>
          <p className="max-w-2xl text-sm text-muted-foreground">
            Create, review, assign, update, and archive prospective leads within
            your authorized tenant and team scope.
          </p>
        </section>

        <LeadWorkspace />
      </div>
    </AppShell>
  );
}
