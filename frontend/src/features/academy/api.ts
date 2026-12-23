import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { CARD } from "../card/api";

export type Category = "crypto" | "finance" | "trading" | "technical" | "risk" | "ai" | "derivatives" | "defi";
export type LessonLevel = "beginner" | "intermediate" | "advanced";

export interface LessonSummary {
  id: number;
  category: Category;
  level: LessonLevel;
  title: string;
  summary: string;
  minutes: number;
  has_video: boolean;
  is_watched: boolean;
  is_passed: boolean;
  /** Watched, and quiz passed. */
  is_complete: boolean;
}

export interface VideoLesson extends LessonSummary {
  video_url: string | null;
  transcript: string;
  takeaways: string[];
  questions: { question: string; options: string[] }[];
  quiz_score: number | null;
}

export interface VideoQuizResult {
  score: number;
  passed: boolean;
  results: { chosen: number; correct: number; explanation: string }[];
}

export type DayState = "done" | "frozen" | "missed" | "today" | "future";

export interface Streak {
  current: number;
  longest: number;
  freezes: number;
  is_done_today: boolean;
  /** Monday to Sunday. */
  week: { day: string; state: DayState }[];
  next_bonus_days: number | null;
  next_bonus_points: number | null;
}

export interface LevelStep {
  number: number;
  name: string;
  /** Points needed to reach it. */
  points: number;
  is_reached: boolean;
}

export interface Claim {
  id: number;
  amount: number;
  status: "pending" | "paid" | "refused";
  created_at: string;
  decided_at: string | null;
}

export interface Rewards {
  points: number;
  goal: number;
  /** Promotional demo dollars. */
  prize: number;
  level: number;
  levels: LevelStep[];
  streak: Streak;
  recent: { source: "video" | "video_quiz" | "course_quiz" | "streak"; label: string; points: number; created_at: string }[];
  claim: Claim | null;
}

export interface ClaimLine extends Claim {
  username: string;
  points: number;
}

export interface VideoLine {
  id: number;
  category: Category;
  title: string;
  video_url: string | null;
  is_published: boolean;
}

export const ACADEMY = ["academy"];
export const REWARDS = ["rewards"];

export function useLessons() {
  return useQuery({ queryKey: [...ACADEMY, "lessons"], queryFn: () => api<LessonSummary[]>("/academy/lessons") });
}

export function useLesson(id: number) {
  return useQuery({ queryKey: [...ACADEMY, "lesson", id], queryFn: () => api<VideoLesson>(`/academy/lessons/${id}`) });
}

export function useRewards() {
  return useQuery({ queryKey: REWARDS, queryFn: () => api<Rewards>("/rewards") });
}

export function useClaims() {
  return useQuery({ queryKey: [...REWARDS, "claims"], queryFn: () => api<ClaimLine[]>("/admin/rewards/claims") });
}

export function useVideoLines() {
  return useQuery({ queryKey: [...ACADEMY, "admin"], queryFn: () => api<VideoLine[]>("/admin/academy/lessons") });
}

/** Whatever earns points also moves the level, the streak and the tier of the card. */
export function useAcademyChange<T = undefined>(method: "POST" | "PUT" = "POST") {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ path, body }: { path: string; body?: unknown }) => api<T>(path, { method, body }),
    onSettled: () => Promise.all([ACADEMY, REWARDS, CARD].map((queryKey) => queryClient.invalidateQueries({ queryKey }))),
  });
}
