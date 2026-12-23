import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { PORTFOLIOS } from "../portfolio/api";
import { percent } from "../portfolio/format";

export type Level = "beginner" | "professional";
export type Topic = "trading" | "stock" | "bond" | "commodity" | "currency" | "risk" | "strategy";
export type Widget = "cost" | "bond" | "currency" | "mix";

export interface CourseSummary {
  id: number;
  title: string;
  summary: string;
  level: Level;
  topic: Topic;
  lessons: number;
  lessons_done: number;
  has_quiz: boolean;
  quiz_score: number | null;
  quiz_passed: boolean;
  has_exercise: boolean;
  exercise_passed: boolean;
}

export interface Progress {
  lessons: number;
  lessons_done: number;
  quizzes: number;
  quizzes_passed: number;
  exercises: number;
  exercises_passed: number;
  next_course_id: number | null;
}

export interface Rule {
  name: string;
  level: number | null;
}

export interface RuleResult {
  name: string;
  value: number | null;
  level: number;
  met: boolean;
}

export interface Exercise {
  id: number;
  title: string;
  instructions: string;
  rules: Rule[];
  portfolio_id: number | null;
}

export interface Course extends CourseSummary {
  lesson_list: { id: number; title: string; content: string; widget: Widget | null; is_done: boolean }[];
  questions: { id: number; question: string; options: string[] }[];
  exercise: Exercise | null;
  pass_score: number;
}

export interface QuizResult {
  score: number;
  passed: boolean;
  results: { question_id: number; chosen: number; correct: number; explanation: string }[];
}

/** Changes as fractions: -0.05 is a fall of 5%. */
export interface Week {
  shares: number;
  bonds: number;
  gold: number;
  headline: string;
}

export type Split = Omit<Week, "headline">;

export interface Scenario {
  id: number;
  name: string;
  description: string;
  kind: "simulated" | "historical";
  total_weeks: number;
  open_run_id: number | null;
  plays: number;
  best_result: number | null;
  passed: boolean;
}

export interface Run {
  id: number;
  scenario_id: number;
  name: string;
  description: string;
  kind: "simulated" | "historical";
  total_weeks: number;
  weeks: Week[];
  splits: Split[];
  values: number[];
  cost_rate: number;
  outcome: {
    result: number;
    shares_only: number;
    equal_parts: number;
    largest_fall: number;
    shares_largest_fall: number;
    costs: number;
    passed: boolean;
  } | null;
  first_day: string | null;
  last_day: string | null;
}

export interface Challenge {
  id: number;
  title: string;
  description: string;
  starts_at: string;
  ends_at: string;
  status: "upcoming" | "running" | "finished";
  participants: number;
  has_joined: boolean;
  portfolio_id: number | null;
}

export interface ChallengeDetail extends Challenge {
  ranking: { rank: number; username: string; total_return: number; is_me: boolean }[];
}

export const LEVELS: Record<Level, string> = { beginner: "Beginner", professional: "Advanced" };

export const TOPICS: Record<Topic, string> = {
  trading: "Trading",
  stock: "Shares",
  bond: "Bonds",
  commodity: "Commodities",
  currency: "Currencies",
  risk: "Risk",
  strategy: "Strategies",
};

const share = (value: number) => percent(value, 1);
const count = (value: number) => value.toFixed(0);

/** Rules of an exercise: what is measured, and how the level is written. */
export const RULES: Record<string, { label: string; needs: string; show: (value: number) => string }> = {
  min_positions: { label: "Number of positions", needs: "At least", show: count },
  min_classes: { label: "Classes of assets", needs: "At least", show: count },
  min_invested: { label: "Part of the money invested", needs: "At least", show: share },
  max_position: { label: "Largest position", needs: "At most", show: share },
  max_value_at_risk: { label: "Value at Risk for one day", needs: "At most", show: (value) => percent(value, 2) },
  all_protected: { label: "Positions with a stop-loss", needs: "All of them:", show: count },
};

export const ASSETS = { shares: "Shares (S&P 500 fund)", bonds: "Bonds (US, about 10 years)", gold: "Gold" } as const;
export const ASSET_LIST = Object.keys(ASSETS) as (keyof typeof ASSETS)[];

export const moment = (value: string) =>
  new Date(value).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });

export const LEARNING = ["learning"];

export function useProgress() {
  return useQuery({
    queryKey: [...LEARNING, "overview"],
    queryFn: () => api<{ progress: Progress; courses: CourseSummary[] }>("/learning"),
  });
}

export function useCourse(id: number) {
  return useQuery({ queryKey: [...LEARNING, "course", id], queryFn: () => api<Course>(`/learning/courses/${id}`) });
}

export function useScenarios() {
  return useQuery({ queryKey: [...LEARNING, "scenarios"], queryFn: () => api<Scenario[]>("/scenarios") });
}

export const runKey = (id: number) => [...LEARNING, "run", id];

export function useRun(id: number) {
  return useQuery({ queryKey: runKey(id), queryFn: () => api<Run>(`/scenarios/runs/${id}`) });
}

export function useChallenges() {
  return useQuery({ queryKey: [...LEARNING, "challenges"], queryFn: () => api<Challenge[]>("/challenges") });
}

export function useChallenge(id: number) {
  return useQuery({
    queryKey: [...LEARNING, "challenge", id],
    queryFn: () => api<ChallengeDetail>(`/challenges/${id}`),
    // The market moves: so does the ranking, until the end.
    refetchInterval: ({ state }) => (state.data?.status === "finished" ? false : 5000),
  });
}

/** Anything the learner does. Exercises and challenges also open or close a portfolio. */
export function useLearningChange<T = undefined>(method: "POST" | "PUT" = "POST") {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ path, body }: { path: string; body?: unknown }) => api<T>(path, { method, body }),
    onSettled: () =>
      // Lessons and quizzes of courses also count for the streak and the points.
      Promise.all([LEARNING, PORTFOLIOS, ["rewards"]].map((queryKey) => queryClient.invalidateQueries({ queryKey }))),
  });
}
