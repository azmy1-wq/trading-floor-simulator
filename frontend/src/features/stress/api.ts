import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { percent } from "../portfolio/format";

export type Category = "conventional" | "non_conventional";
export type Factor =
  | "interest_rate" | "equity_market" | "unemployment" | "gdp" | "default_rate" | "asset_quality" | "income";
/** Size of each shock in years 1, 2 and 3. */
export type Shocks = Partial<Record<Factor, number[]>>;
export type Level = "solid" | "fragile" | "below_minimum";

export interface Bank {
  id: number;
  name: string;
  category: Category;
  is_synthetic: boolean;
  data_source: string;
  fiscal_year: number;
  currency: string;
  figures: Record<string, number>;
  financing_mix: Record<string, number>;
  estimated: string[];
}

export interface Scenario {
  id: number;
  name: string;
  description: string;
  origin: "predefined" | "user" | "generated";
  is_public: boolean;
  shocks: Shocks;
}

export interface BadLoanModel {
  version: number;
  countries: number;
  is_synthetic: boolean;
  is_useful: boolean;
  error: number;
}

export interface Assumptions {
  loss_given_default: number;
  payout: number;
  alpha: number;
  tier1_minimum: number;
  capital_minimum: number;
}

export interface Overview {
  banks: Bank[];
  scenarios: Scenario[];
  assumptions: Assumptions;
  model: BadLoanModel | null;
}

export type Values = Record<string, number>;
export type Cause = "credit" | "market" | "margin" | "income";

export interface Run {
  id: number;
  bank_id: number;
  scenario: string;
  resilience_level: Level;
  /** Today, then three years: without and with the shocks. */
  baseline: Values[];
  stressed: Values[];
  losses: Record<Cause | "depositors", number>;
  breaking_point: number | null;
  contributions: { factor: Factor; effects: Values }[];
}

export interface TestSummary {
  id: number;
  created_at: string;
  banks: string[];
  scenarios: string[];
}

export interface StressTest extends TestSummary {
  assumptions: Assumptions;
  model: BadLoanModel;
  bank_details: Bank[];
  shocks: Record<string, Shocks>;
  runs: Run[];
}

export type Group = "capital" | "bad_loans" | "profitability" | "holdings" | "rate_link" | "risk_sharing" | "partnerships";

export interface Difference {
  first: string;
  second: string;
  scenario: string;
  first_impact: number;
  second_impact: number;
  effects: { group: Group; effect: number }[];
}

export interface Generated {
  severity: string;
  cases: number;
  npl_rise: number;
  is_synthetic: boolean;
  shocks: Shocks;
}

export const FACTORS: Record<Factor, { label: string; size: string; unit: string; max: number }> = {
  interest_rate: { label: "Rise in interest rates", size: "Points above today", unit: " points", max: 15 },
  equity_market: { label: "Fall in share prices", size: "% lost during the year", unit: "%", max: 90 },
  unemployment: { label: "Rise in unemployment", size: "Points above today", unit: " points", max: 20 },
  gdp: { label: "Recession", size: "Points of growth lost in the year", unit: " points", max: 20 },
  default_rate: { label: "More defaults", size: "% more than in a usual year", unit: "%", max: 500 },
  asset_quality: { label: "Fall in the value of guarantees", size: "% below today", unit: "%", max: 90 },
  income: { label: "Fall in the bank's income", size: "% below today", unit: "%", max: 90 },
};
export const FACTOR_LIST = Object.keys(FACTORS) as Factor[];

/** `isRiseGood`: the direction that helps the bank. */
export const INDICATORS: Record<string, { label: string; isRiseGood: boolean }> = {
  capital_ratio: { label: "Total capital ratio", isRiseGood: true },
  tier1_ratio: { label: "Tier 1 capital ratio", isRiseGood: true },
  npl_ratio: { label: "Bad loan ratio", isRiseGood: false },
  coverage: { label: "Provisions / bad loans", isRiseGood: true },
  roa: { label: "Return on assets", isRiseGood: true },
  roe: { label: "Return on equity", isRiseGood: true },
  liquidity: { label: "Liquid assets / deposits", isRiseGood: true },
  loss_share: { label: "Added losses / today's capital", isRiseGood: false },
  shared_capital_ratio: { label: "Capital ratio with shared risk", isRiseGood: true },
};
export const INDICATOR_LIST = Object.keys(INDICATORS);

export const CATEGORIES: Record<Category, string> = {
  conventional: "Conventional",
  non_conventional: "Non-conventional",
};

export const LEVELS: Record<Level, { label: string; style: string }> = {
  solid: { label: "Solid", style: "badge badge-good" },
  fragile: { label: "Fragile", style: "badge badge-warn" },
  below_minimum: { label: "Below minimum", style: "badge badge-bad" },
};

export const CAUSES: Record<Cause, string> = {
  credit: "Loans and financing",
  market: "Bonds and shares held",
  margin: "Margin squeezed by interest rates",
  income: "Lower income",
};

export const GROUPS: Record<Group, string> = {
  capital: "Capital at the start",
  bad_loans: "Size and quality of the loans",
  profitability: "Usual profit",
  holdings: "Bonds, shares and cash held",
  rate_link: "Business model: link to interest rates",
  risk_sharing: "Business model: depositors who share profits and losses",
  partnerships: "Business model: partnerships with clients",
};

export const BUSINESS_MODEL: Group[] = ["rate_link", "risk_sharing", "partnerships"];

/** A difference between two ratios, in points, with its sign. */
export function signed(value: number): string {
  const size = Math.abs(value * 100).toFixed(1);
  return size === "0.0" ? size : `${value > 0 ? "▲ +" : "▼ −"}${size}`;
}
export const points = (value: number) => `${signed(value)} points`;

export const share = (value: number | undefined) => (value === undefined ? "" : percent(value));

/** Change of an indicator after three years, caused by the shocks. */
export const impact = (run: Run, indicator: string) =>
  (run.stressed.at(-1)?.[indicator] ?? 0) - (run.baseline.at(-1)?.[indicator] ?? 0);

const OVERVIEW = ["stress"];
const TESTS = ["stress-tests"];

export function useOverview() {
  return useQuery({
    queryKey: OVERVIEW,
    queryFn: () => api<Overview>("/stress"),
    // Until the first training ends, nothing else announces the model.
    refetchInterval: ({ state }) => (state.data?.model === null ? 5000 : false),
  });
}

export function useSavedTests() {
  return useQuery({ queryKey: TESTS, queryFn: () => api<TestSummary[]>("/stress/tests") });
}

export function useStressTest(id: number) {
  // A finished test never changes.
  return useQuery({
    queryKey: [...TESTS, id], queryFn: () => api<StressTest>(`/stress/tests/${id}`), staleTime: Infinity,
  });
}

export function useRunTest(onDone: (id: number) => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { bank_ids: number[]; scenario_ids: number[] }) =>
      api<StressTest>("/stress/tests", { method: "POST", body }),
    onSuccess: (test) => {
      queryClient.setQueryData([...TESTS, test.id], test);
      void queryClient.invalidateQueries({ queryKey: TESTS, exact: true });
      onDone(test.id);
    },
  });
}

export function useDeleteTest(onDone: (id: number) => Promise<void>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<undefined>(`/stress/tests/${id}`, { method: "DELETE" }),
    onSuccess: (_, id) => onDone(id),
    onSettled: () => queryClient.invalidateQueries({ queryKey: TESTS, exact: true }),
  });
}

export function useDifference(test: number, scenario: string, first: string, second: string) {
  const query = new URLSearchParams({ scenario, first, second }).toString();
  return useQuery({
    queryKey: ["stress-difference", test, query],
    queryFn: () => api<Difference>(`/stress/tests/${test}/difference?${query}`),
    enabled: first !== second,
    staleTime: Infinity,
  });
}

export interface ScenarioBody {
  name: string;
  description: string;
  shocks: Shocks;
  is_public: boolean;
  origin: "user" | "generated";
}

export function useScenarioCommand(onDone: () => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id?: number; body?: ScenarioBody }) =>
      api<unknown>(`/stress/scenarios${id === undefined ? "" : `/${id}`}`, {
        method: body === undefined ? "DELETE" : id === undefined ? "POST" : "PUT",
        body,
      }),
    onSuccess: onDone,
    onSettled: () => queryClient.invalidateQueries({ queryKey: OVERVIEW }),
  });
}

export function useGenerated() {
  return useMutation({
    mutationFn: (severity: string) => api<Generated>(`/stress/scenarios/generated?severity=${severity}`),
  });
}
