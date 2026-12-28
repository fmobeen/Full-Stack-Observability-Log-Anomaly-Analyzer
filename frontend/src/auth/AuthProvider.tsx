import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { keycloak, initializeKeycloak } from "./keycloak";

type AuthContextValue = {
  username: string;
  logout: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    void initializeKeycloak()
      .then((authenticated) => {
        if (!active) return;
        if (authenticated) {
          setStatus("ready");
        } else {
          setError("Keycloak did not authenticate the session.");
          setStatus("error");
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setError(reason instanceof Error ? reason.message : "Could not connect to Keycloak.");
          setStatus("error");
        }
      });
    return () => { active = false; };
  }, []);

  const value = useMemo<AuthContextValue>(() => ({
    username: typeof keycloak.tokenParsed?.preferred_username === "string"
      ? keycloak.tokenParsed.preferred_username
      : "Signed in",
    logout: () => { void keycloak.logout({ redirectUri: window.location.origin }); }
  }), [status]);

  if (status === "loading") {
    return <main className="grid min-h-screen place-items-center bg-canvas text-sm text-muted">Connecting to Keycloak…</main>;
  }
  if (status === "error") {
    return <main className="grid min-h-screen place-items-center bg-canvas px-5 text-center text-rose-300">{error}</main>;
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("useAuth must be used within AuthProvider");
  return auth;
}
