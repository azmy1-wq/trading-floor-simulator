import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";

export interface Parameter {
  key: string;
  value: string;
  description: string;
  updated_at: string;
}

export function useParameters() {
  return useQuery({ queryKey: ["parameters"], queryFn: () => api<Parameter[]>("/parameters") });
}

export function useUpdateParameter() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ key, value }: { key: string; value: string }) =>
      api<Parameter>(`/parameters/${key}`, { method: "PUT", body: { value } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["parameters"] }),
  });
}
