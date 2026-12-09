export interface WebEnvConfig {
  appName: string;
  apiBaseUrl: string;
}

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";

export function getWebEnvConfig(): WebEnvConfig {
  const appName = process.env.NEXT_PUBLIC_APP_NAME?.trim() || "MatriX";
  const rawBaseUrl =
    process.env.NEXT_PUBLIC_API_BASE_URL?.trim() || DEFAULT_API_BASE_URL;

  let parsed: URL;
  try {
    parsed = new URL(rawBaseUrl);
  } catch {
    throw new Error(
      `Invalid NEXT_PUBLIC_API_BASE_URL ('${rawBaseUrl}'). Expected an http:// or https:// URL.`
    );
  }

  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new Error(
      `Unsupported protocol in NEXT_PUBLIC_API_BASE_URL ('${parsed.protocol}'). Use http: or https:.`
    );
  }

  return {
    appName,
    apiBaseUrl: rawBaseUrl.replace(/\/+$/, ""),
  };
}

