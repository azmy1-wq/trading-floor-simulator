import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { ApiError, onAccessExpired, setAccessToken } from "../../lib/api";
import { authApi, refreshSession, type Profile, type SignedIn } from "./api";

interface Auth {
  /** undefined while the session is being restored, null when signed out. */
  user: Profile | null | undefined;
  /** Set when the session could not be checked, for example without network. */
  problem: string | null;
  /** The session ended by itself, for example after 7 days. */
  hasExpired: boolean;
  /** The user pressed "Sign out": the next person starts from the first page. */
  hasLeft: boolean;
  can: (permission: string) => boolean;
  accept: (answer: SignedIn) => void;
  updateUser: (user: Profile) => void;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<Auth | null>(null);

export function useAuth(): Auth {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("useAuth must be used inside AuthProvider");
  return auth;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<Profile | null | undefined>(undefined);
  const [problem, setProblem] = useState<string | null>(null);
  const [hasExpired, setHasExpired] = useState(false);
  const [hasLeft, setHasLeft] = useState(false);
  const wasSignedIn = useRef(false);

  const accept = useCallback((answer: SignedIn) => {
    setAccessToken(answer.access_token);
    setProblem(null);
    setHasExpired(false);
    setHasLeft(false);
    wasSignedIn.current = true;
    setUser(answer.user);
  }, []);

  const clear = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    // The next person on this computer must not see this user's data.
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    const renew = async () => {
      try {
        accept(await refreshSession());
        return true;
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          setHasExpired(wasSignedIn.current);
          clear();
        } else throw error;
        return false;
      }
    };
    onAccessExpired(renew);
    renew().catch((error: Error) => {
      setProblem(error.message);
      setUser(null);
    });
    return () => onAccessExpired(null);
  }, [accept, clear]);

  const value = useMemo<Auth>(
    () => ({
      user,
      problem,
      hasExpired,
      hasLeft,
      can: (permission) => user?.permissions.includes(permission) ?? false,
      accept,
      updateUser: setUser,
      signOut: async () => {
        await authApi.signOut();
        wasSignedIn.current = false;
        setHasLeft(true);
        clear();
      },
    }),
    [user, problem, hasExpired, hasLeft, accept, clear],
  );
  return <AuthContext value={value}>{children}</AuthContext>;
}
