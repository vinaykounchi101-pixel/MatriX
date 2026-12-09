import { AppShell } from "@/components/layout/app-shell";
import { SignInForm } from "@/features/auth/sign-in-form";
import { getWebEnvConfig } from "@/lib/config/env";

export default function SignInPage() {
  const { appName } = getWebEnvConfig();

  return (
    <AppShell appName={appName}>
      <SignInForm />
    </AppShell>
  );
}
