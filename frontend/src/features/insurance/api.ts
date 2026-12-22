import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";

export type VariableName = "driver_age" | "bonus_malus" | "vehicle_age" | "vehicle_power" | "fuel" | "area";
export type Profile = Record<VariableName, string | number>;

export interface Variable {
  name: VariableName;
  label: string;
  classes: string[];
  /** False: the user gives a number, which belongs to one of the classes. */
  is_choice: boolean;
}

export interface PricingModel {
  id: number;
  name: string;
  created_at: string;
  is_synthetic: boolean;
  tariff: {
    base_frequency: number;
    base_severity: number;
    frequency_factors: Partial<Record<VariableName, number[]>>;
    severity_factors: Partial<Record<VariableName, number[]>>;
  };
  /** Measured on contracts that the model did not see. */
  metrics: {
    contracts: number;
    expected_claims: number;
    observed_claims: number;
    expected_cost: number;
    observed_cost: number;
    explained: number;
    groups: { expected: number; observed: number }[];
  };
}

export interface ProductBody {
  name: string;
  model_id: number;
  months: number;
  deductible: number;
  coverage_limit: number | null;
  safety: number;
  expenses: number;
  profit: number;
}
export interface Product extends ProductBody {
  id: number;
}

export interface Price {
  yearly_frequency: number;
  claim_probability: number;
  payment_probability: number;
  average_claim: number;
  average_payment: number;
  expected_claims: number;
  safety: number;
  expenses: number;
  profit: number;
  premium: number;
}

export interface Quote {
  id: number;
  product_id: number;
  product: string;
  created_at: string;
  profile: Profile;
  price: Price;
  average_cost: number;
  factors: { name: VariableName; label: string; factor: number }[];
}

export interface Simulation {
  contracts: number;
  charged: number;
  years: number;
  premiums: number;
  expenses: number;
  expected_claims: number;
  average_claims: number;
  worst_claims: number;
  loss_probability: number;
  capital: number;
  edges: number[];
  counts: number[];
}

export interface ClassMargin {
  label: string;
  years: number;
  premiums: number;
  flat_premiums: number;
  expected_claims: number;
  observed_claims: number;
}

export interface TriangleSummary {
  id: number;
  name: string;
  source: string;
  is_public: boolean;
}

export interface Triangle extends TriangleSummary {
  first_year: number;
  amounts: number[][];
  reserve: {
    factors: number[];
    completed: number[][];
    paid: number[];
    final: number[];
    reserves: number[];
    total: number;
    error: number | null;
  };
}

export interface Overview {
  data: { description: string; contracts: number; claims: number; is_synthetic: boolean } | null;
  variables: Variable[];
  models: PricingModel[];
  products: Product[];
  quotes: Quote[];
  triangles: TriangleSummary[];
}

const OVERVIEW = ["insurance"];

export function useOverview() {
  return useQuery({
    queryKey: OVERVIEW,
    queryFn: () => api<Overview>("/actuarial"),
    // Nothing else announces the end of the first download.
    refetchInterval: ({ state }) => (state.data?.data === null ? 5000 : false),
  });
}

/** Create, change or delete something, then read the lists again. */
export function useCommand<Result = unknown>(onDone?: (result: Result) => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ method = "POST", path, body }: { method?: "POST" | "PUT" | "DELETE"; path: string; body?: unknown }) =>
      api<Result>(`/actuarial/${path}`, { method, body }),
    onSuccess: async (result) => {
      await queryClient.invalidateQueries({ queryKey: OVERVIEW });
      // A product may have changed.
      void queryClient.invalidateQueries({ queryKey: ["insurance-margins"] });
      onDone?.(result);
    },
  });
}

export function useMargins(product: number, variable: VariableName) {
  return useQuery({
    queryKey: ["insurance-margins", product, variable],
    queryFn: () => api<ClassMargin[]>(`/actuarial/products/${product}/margins?variable=${variable}`),
  });
}

export function useSimulation(quote: number, contracts: number, premium: number) {
  const query = new URLSearchParams({ contracts: String(contracts), premium: String(premium) }).toString();
  return useQuery({
    queryKey: ["insurance-simulation", quote, query],
    queryFn: () => api<Simulation>(`/actuarial/quotes/${quote}/simulation?${query}`),
    // The same draw every time.
    staleTime: Infinity,
    placeholderData: (previous) => previous,
  });
}

export function useTriangle(id: number) {
  return useQuery({
    queryKey: ["insurance-triangle", id],
    queryFn: () => api<Triangle>(`/actuarial/triangles/${id}`),
    staleTime: Infinity,
  });
}

export function whole(value: number): string {
  return (Math.round(value) || 0).toLocaleString("en-US").replace("-", "−");
}

export function euros(value: number, digits = 0): string {
  const size = Math.abs(value).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  return `${value < 0 && Number(size.replaceAll(",", "")) !== 0 ? "−" : ""}€${size}`;
}
