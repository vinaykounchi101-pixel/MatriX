import { AppShell } from "@/components/layout/app-shell";
import { BackendStatusPanel } from "@/components/layout/backend-status-panel";
import { OrganizationWorkspace } from "@/features/organizations/organization-workspace";
import { getWebEnvConfig } from "@/lib/config/env";

export default function HomePage() {
  const { appName } = getWebEnvConfig();

  return (
    <AppShell appName={appName}>
      <div className="space-y-6">
        <section className="space-y-2">
          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
            {appName} Identity &amp; Multi-Tenant Foundation
          </h1>
          <p className="max-w-2xl text-sm text-muted-foreground">
            Custom FastAPI authentication, organization workspaces, and
            role-based access control built on the MatriX P0 foundation.
          </p>
        </section>

        <OrganizationWorkspace />

        <BackendStatusPanel />
      </div>
    </AppShell>
  );
}

