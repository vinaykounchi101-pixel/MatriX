import { AppShell } from "@/components/layout/app-shell";
import { RegisterForm } from "@/features/auth/register-form";
import { getWebEnvConfig } from "@/lib/config/env";

export default function RegisterPage() {
  const { appName } = getWebEnvConfig();

  return (
    <AppShell appName={appName}>
      <RegisterForm />
    </AppShell>
  );
}
