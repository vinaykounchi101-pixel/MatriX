import { AppShell } from "@/components/layout/app-shell";
import { PipelineWorkspace } from "@/features/pipelines/pipeline-workspace";
import { getWebEnvConfig } from "@/lib/config/env";

export default function PipelinesPage() {
  const { appName } = getWebEnvConfig();

  return (
    <AppShell appName={appName} badgeText="CRM Slice 3">
      <div className="space-y-6">
        <section className="space-y-2">
          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
            Configurable Pipelines &amp; Stages
          </h1>
          <p className="max-w-2xl text-sm text-muted-foreground">
            Define industry-neutral pipelines, stage ordering, and required
            transition fields for your organization.
          </p>
        </section>

        <PipelineWorkspace />
      </div>
    </AppShell>
  );
}
