import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../../lib/api";

export interface Parameter {
  key: string;
  value: string;
  description: string;
  updated_at: string;
}

export function useParameters() {
  return useQuery({
    queryKey: ["parameters"],
    queryFn: () => apiGet<Parameter[]>("/parameters"),
  });
}
