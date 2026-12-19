// Who is logged in. The token lives in localStorage (api/client.js), so each browser window
// (Chrome, Incognito, Edge) can be a different person for the 3-person demo.
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiGet, apiPost, getToken, LOGGED_OUT_EVENT, setToken } from "../api/client.js";
import { askWhileStarting } from "../lib/whileStarting.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  // True until we know whether the saved token still works (so pages don't flash "Log in").
  const [checking, setChecking] = useState(() => Boolean(getToken()));

  // While the backend is still starting, ask again every 2 s for up to 30 s (lib/whileStarting.js), so a
  // saved login isn't shown as logged out. A 401 is a real answer: client.js already cleared the token.
  useEffect(() => {
    if (!getToken()) return;
    return askWhileStarting(
      () => apiGet("/api/me"),
      (me) => {
        setUser(me);
        setChecking(false);
      },
      () => {
        setUser(null);
        setChecking(false);
      },
    );
  }, []);

  // client.js fires this when the server says our token is no longer valid.
  useEffect(() => {
    const forget = () => setUser(null);
    window.addEventListener(LOGGED_OUT_EVENT, forget);
    return () => window.removeEventListener(LOGGED_OUT_EVENT, forget);
  }, []);

  /** After /api/auth/verify-otp or /api/auth/demo-login: remember the token and the user. */
  const finishLogin = useCallback((result) => {
    setToken(result.token);
    setUser(result.user);
  }, []);

  const logOut = useCallback(async () => {
    await apiPost("/api/auth/logout").catch(() => {}); // even if the server is down, forget locally
    setToken(null);
    setUser(null);
  }, []);

  const value = { user, checking, finishLogin, logOut, setUser };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
