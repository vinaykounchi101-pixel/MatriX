import * as React from "react";

import { Badge } from "@/components/primitives/badge";

interface AppShellProps {
  appName?: string;
  children: React.ReactNode;
}

export function AppShell({ appName = "MatriX", children }: AppShellProps) {
  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col">
      <header className="border-b border-border bg-card">
        <div className="mx-auto flex h-14 w-full max-w-5xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div
              aria-hidden="true"
              className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-xs font-semibold text-primary-foreground"
            >
              M
            </div>
            <div>
              <span className="text-sm font-semibold tracking-tight">
                {appName}
              </span>
              <span className="ml-2 hidden text-xs text-muted-foreground sm:inline">
                Universal CRM &amp; Call Intelligence
              </span>
            </div>
          </div>
          <Badge variant="neutral">P0 Foundation Shell</Badge>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 sm:px-6">
        {children}
      </main>

      <footer className="border-t border-border bg-card/50">
        <div className="mx-auto flex w-full max-w-5xl flex-col gap-1 px-4 py-4 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <span>{appName} Engineering Foundation</span>
          <span>Environment-driven shell — no tenant or CRM modules active in P0</span>
        </div>
      </footer>
    </div>
  );
}

