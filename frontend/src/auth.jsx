import { createContext, useContext, useMemo, useState } from "react";

const AuthContext = createContext(null);
const KEY = "bookit_session";

function load() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(load);

  const value = useMemo(
    () => ({
      session,
      login(data) {
        const next = { token: data.access_token, role: data.role, slug: data.business_slug };
        localStorage.setItem(KEY, JSON.stringify(next));
        setSession(next);
      },
      logout() {
        localStorage.removeItem(KEY);
        setSession(null);
      },
    }),
    [session]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
