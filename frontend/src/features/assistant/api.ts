import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { api, apiStream } from "../../lib/api";
import { report } from "../guide/signals";

export interface Message {
  id: number;
  role: "user" | "assistant";
  content: string;
  /** Who wrote the answer: an AI model, or prepared texts. */
  source: "model" | "rules" | null;
  created_at: string;
}

export interface Conversation {
  mode: "model" | "rules";
  messages: Message[];
}

/** What is on the screen. Only these two values are sent with a question. */
export interface ScreenContext {
  symbol: string | null;
  lesson_id: number | null;
}

const ASSISTANT = ["assistant"];

export function useConversation(enabled: boolean) {
  return useQuery({ queryKey: ASSISTANT, queryFn: () => api<Conversation>("/assistant"), enabled });
}

export function useClearConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api<undefined>("/assistant", { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ASSISTANT }),
  });
}

/** The question and the answer being written, until the stored conversation holds both. */
export function useAsk() {
  const queryClient = useQueryClient();
  const [pending, setPending] = useState<{ question: string; answer: string } | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const send = useCallback(async (question: string, context: ScreenContext) => {
    setError(null);
    setPending({ question, answer: "" });
    try {
      await apiStream("/assistant/messages", { text: question, context }, (answer) => {
        setPending({ question, answer });
        report("assistant");
      });
    } catch (problem) {
      setError(problem instanceof Error ? problem : new Error("The assistant did not answer."));
    }
    await queryClient.invalidateQueries({ queryKey: ASSISTANT });
    setPending(null);
  }, [queryClient]);
  return { pending, error, send };
}
