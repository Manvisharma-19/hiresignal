// Keeps track of who is logged in, for the whole app.
import { createContext, useContext, useEffect, useState } from "react";
import { api, storage } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(() => storage.get("session"));

  useEffect(() => {
    const onExpired = () => setSession(null);
    window.addEventListener("session-expired", onExpired);
    return () => window.removeEventListener("session-expired", onExpired);
  }, []);

  const save = (data) => {
    const s = { token: data.access_token, role: data.role, name: data.full_name };
    storage.set("session", s);
    setSession(s);
    return s;
  };

  const value = {
    session,
    login: async (email, password) => save(await api.login(email, password)),
    register: async (form) => save(await api.register(form)),
    logout: () => {
      storage.remove("session");
      setSession(null);
    },
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
