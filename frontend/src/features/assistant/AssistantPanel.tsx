import { PanelRight, SendHorizontal, Sparkles, Trash2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { matchPath, useLocation } from "react-router";
import { FormMessage } from "../../lib/forms";
import { Markdown } from "../../lib/markdown";
import { Failure, Loading } from "../../lib/ui";
import { useAsk, useClearConversation, useConversation, type ScreenContext } from "./api";
import "../../styles/assistant.css";

const DOCKED = "assistant-docked";
const ASSET_PAGES = ["/trade/:symbol", "/market/:symbol", "/analysis/:symbol", "/explain/:symbol"];

function useScreen(): ScreenContext {
  const { pathname } = useLocation();
  const symbol = ASSET_PAGES.map((path) => matchPath(path, pathname)?.params.symbol).find(Boolean);
  const lesson = Number(matchPath("/learn/videos/:id", pathname)?.params.id);
  // The Trading page without a symbol opens the last asset.
  return { symbol: symbol ?? (pathname === "/trade" ? localStorage.getItem("traded-symbol") : null), lesson_id: lesson || null };
}

/** Questions that fit the page. */
function suggestions({ symbol, lesson_id }: ScreenContext): string[] {
  if (lesson_id) return ["Explain this lesson in simple words", "Give me an example", "What is a stop-loss?", "How do I earn points?"];
  if (symbol) return ["Market or limit order?", "How do take-profit and stop-loss work?", "How much should I buy?", "How do I read a candle?"];
  return ["Market or limit order?", "Cross or isolated margin?", "How do take-profit and stop-loss work?", "How much should I risk on one trade?", "What does RSI tell me?"];
}

/** Asked by a button of the page. Each press makes a new object, even with the same words. */
export interface Asked {
  text: string;
}

/** The last one sent. Kept outside, so that opening the panel again does not send it twice. */
let lastSent: Asked | null = null;

export function AssistantPanel({ question, onClose }: {
  question: Asked | null;
  onClose: () => void;
}) {
  const conversation = useConversation(true);
  const clear = useClearConversation();
  const { pending, error, send } = useAsk();
  const screen = useScreen();
  const [draft, setDraft] = useState("");
  const [isDocked, setIsDocked] = useState(() => localStorage.getItem(DOCKED) === "yes");
  const list = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const { data } = conversation;
  const isBusy = pending !== null;

  const submit = (words: string) => {
    if (!words.trim() || isBusy) return;
    setDraft("");
    void send(words.trim(), screen);
  };
  useEffect(() => {
    if (question === null || question === lastSent || isBusy) return;
    lastSent = question;
    void send(question.text, screen);
  }, [question, isBusy, send, screen]);
  useEffect(() => input.current?.focus(), []);
  useEffect(() => {
    // The page makes room for the panel while it is docked.
    document.documentElement.classList.toggle("has-assistant", isDocked);
    return () => document.documentElement.classList.remove("has-assistant");
  }, [isDocked]);
  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [data, pending]);

  return (
    <aside
      className="assistant" aria-label="Trading assistant"
      onKeyDown={(event) => { if (event.key === "Escape") onClose(); }}
    >
      <header>
        <Sparkles size={18} aria-hidden="true" />
        <div><h2>Trading assistant</h2>{data && <small>{data.mode === "model" ? "Answers written by AI" : "Prepared answers, no AI key is set"}</small>}</div>
        <button type="button" className="ghost icon" aria-label="Delete the conversation" title="Delete the conversation" disabled={isBusy || clear.isPending || !data?.messages.length} onClick={() => clear.mutate()}><Trash2 size={17} /></button>
        <button
          type="button" className="ghost icon assistant-dock" aria-pressed={isDocked} aria-label="Keep beside the page" title="Keep beside the page"
          onClick={() => {
            localStorage.setItem(DOCKED, isDocked ? "no" : "yes");
            setIsDocked(!isDocked);
          }}
        >
          <PanelRight size={17} />
        </button>
        <button type="button" className="ghost icon" aria-label="Close the assistant" onClick={onClose}><X size={18} /></button>
      </header>
      <div className="assistant-list" data-guide="assistant-answers" ref={list}>
        {conversation.isPending && <Loading />}
        {!data && <Failure error={conversation.error} onRetry={() => void conversation.refetch()} />}
        {data?.messages.length === 0 && !pending && (
          <div className="assistant-hello">
            <strong>Ask about orders, risk, charts or your lesson.</strong>
            <p>It explains how things work. It does not give investment advice and cannot place orders.</p>
          </div>
        )}
        {data?.messages.map(({ id, role, content, source }) => (
          <div key={id} className={`bubble bubble-${role}`}>
            {role === "user" ? content : <Markdown text={content} />}
            {source === "rules" && data.mode === "model" && <small>Prepared answer</small>}
          </div>
        ))}
        {pending && (
          <>
            <div className="bubble bubble-user">{pending.question}</div>
            <div className="bubble bubble-assistant" role="status">
              {pending.answer ? <Markdown text={pending.answer} /> : <span className="typing"><i /><i /><i /><span className="hidden">Writing an answer…</span></span>}
            </div>
          </>
        )}
        <FormMessage error={error ?? clear.error} />
      </div>
      <div className="assistant-chips" data-guide="assistant-questions" role="group" aria-label="Quick questions">
        {suggestions(screen).map((words) => <button key={words} type="button" className="secondary pill small" disabled={isBusy} onClick={() => submit(words)}>{words}</button>)}
      </div>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          submit(draft);
        }}
      >
        <textarea
          ref={input} rows={2} maxLength={1000} aria-label="Your question" placeholder="Ask a question" value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
            event.preventDefault();
            submit(draft);
          }}
        />
        <button type="submit" className="icon" aria-label="Send" disabled={isBusy || !draft.trim()}><SendHorizontal size={18} /></button>
      </form>
    </aside>
  );
}
