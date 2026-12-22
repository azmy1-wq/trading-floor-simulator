import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../../lib/api";

export interface Readiness {
  status: "ok" | "unavailable";
  database: "connected" | "unreachable";
  schema_version: string | null;
  expected_schema_version: string | null;
}

export function useReadiness() {
  return useQuery({
    queryKey: ["system", "ready"],
    queryFn: () => apiGet<Readiness>("/health/ready", [503]),
    refetchInterval: 10_000,
    retry: false,
  });
}
