import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ClerkProvider } from "@clerk/react";
import { itIT } from "@clerk/localizations";
import { STUDIO_NAME } from "@/lib/studio";

// The Italian pack leaves the combined sign-in/up titles untranslated: fill them in.
const localization = {
  ...itIT,
  signIn: {
    ...itIT.signIn,
    start: {
      ...itIT.signIn?.start,
      titleCombined: `Accedi · ${STUDIO_NAME}`,
      subtitleCombined: "Area riservata ai collaboratori dello studio",
    },
  },
  signUp: {
    ...itIT.signUp,
    start: { ...itIT.signUp?.start, subtitleCombined: "Registrati: un amministratore abiliterà il tuo accesso" },
  },
};

const appearance = {
  variables: {
    colorPrimary: "#0F2942",
    colorPrimaryForeground: "#FFFFFF",
    colorForeground: "#0F172A",
    colorBackground: "#FFFFFF",
    colorBorder: "#E2E8F0",
    fontFamily: "'IBM Plex Sans', sans-serif",
    borderRadius: "0.5rem",
  },
};

interface ClerkConfig {
  enabled: boolean;
  publishable_key: string;
  proxy_url: string;
}

// Starts Clerk from the backend's runtime config, so deploy's live keys need no rebuild.
export default function ClerkAuthProvider({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate();
  const [config, setConfig] = useState<ClerkConfig | null>(null);
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const load = async (attempt = 0): Promise<void> => {
      try {
        const cfg = (await (await fetch(`/api/clerk/config`)).json()) as ClerkConfig;
        if (cfg.enabled) {
          if (!cancelled) setConfig(cfg);
          return;
        }
      } catch {
        // backend restarting — retry below
      }
      if (cancelled) return;
      if (attempt >= 20) {
        setUnavailable(true);
        return;
      }
      setTimeout(() => load(attempt + 1), 1500);
    };
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  if (unavailable)
    return <p style={{ padding: 24 }}>Accesso non disponibile al momento. Ricarica la pagina per riprovare.</p>;
  if (!config) return null;
  return (
    <ClerkProvider
      publishableKey={config.publishable_key}
      proxyUrl={config.proxy_url || undefined}
      appearance={appearance}
      localization={localization}
      routerPush={(to) => navigate(to)}
      routerReplace={(to) => navigate(to, { replace: true })}
      signInUrl="/sign-in"
      signUpUrl="/sign-up"
      signInFallbackRedirectUrl="/"
      signUpFallbackRedirectUrl="/"
      afterSignOutUrl="/"
    >
      {children}
    </ClerkProvider>
  );
}
