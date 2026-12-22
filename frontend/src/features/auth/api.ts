import { api } from "../../lib/api";

export type ExperienceLevel = "beginner" | "professional";

export interface Profile {
  id: number;
  username: string;
  email: string;
  full_name: string | null;
  experience_level: ExperienceLevel;
  role: string;
  permissions: string[];
}

export interface SignedIn {
  access_token: string;
  user: Profile;
}

export interface Registration {
  username: string;
  email: string;
  password: string;
  full_name: string | null;
  experience_level: ExperienceLevel;
}

export const authApi = {
  register: (body: Registration) => api<SignedIn>("/auth/register", { method: "POST", body }),
  signIn: (body: { email: string; password: string }) =>
    api<SignedIn>("/auth/sign-in", { method: "POST", body }),
  signOut: () => api<void>("/auth/sign-out", { method: "POST" }),
  changePassword: (body: { current_password: string; new_password: string }) =>
    api<SignedIn>("/auth/password", { method: "PUT", body }),
};

let pending: Promise<SignedIn> | null = null;

/**
 * Renew the session. Each refresh token works once, so calls made at the same
 * time share one request, and browser tabs take turns.
 */
export function refreshSession(): Promise<SignedIn> {
  const request = () => api<SignedIn>("/auth/refresh", { method: "POST" });
  pending ??= Promise.resolve(
    "locks" in navigator ? navigator.locks.request("session-refresh", request) : request(),
  ).finally(() => {
    pending = null;
  });
  return pending;
}
