import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";

export interface Permission {
  code: string;
  description: string;
}

export interface Role {
  id: number;
  name: string;
  description: string;
  permissions: Permission[];
}

export function useRoles() {
  return useQuery({ queryKey: ["roles"], queryFn: () => api<Role[]>("/roles") });
}

export function usePermissions() {
  return useQuery({ queryKey: ["permissions"], queryFn: () => api<Permission[]>("/permissions") });
}
