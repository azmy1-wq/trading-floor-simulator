import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";

export interface Readiness {
  status: "ok" | "unavailable";
  database: "connected" | "unreachable";
  schema_version: string | null;
  expected_schema_version: string | null;
  worker: "running" | "stopped";
}

export function useReadiness() {
  return useQuery({
    queryKey: ["system", "ready"],
    queryFn: () => api<Readiness>("/health/ready", { accept: [503] }),
    refetchInterval: 10_000,
    retry: false,
  });
}
