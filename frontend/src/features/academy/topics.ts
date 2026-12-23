import {
  Bitcoin, Bot, CandlestickChart, ChartNoAxesCombined, ChessKnight, Cog, Compass, Crown, Gem, GitBranch, Layers, PiggyBank, ShieldCheck,
  type LucideIcon,
} from "lucide-react";
import type { Category, LessonLevel } from "./api";

export const TOPIC_LIST: { id: Category; name: string; summary: string; icon: LucideIcon }[] = [
  { id: "crypto", name: "Crypto basics", summary: "Blockchains, tokens and wallets, without the noise.", icon: Bitcoin },
  { id: "finance", name: "Finance fundamentals", summary: "Return, risk, inflation and interest rates.", icon: PiggyBank },
  { id: "trading", name: "Trading foundations", summary: "Orders, the order book and margin.", icon: CandlestickChart },
  { id: "technical", name: "Technical analysis", summary: "Candles, moving averages and momentum.", icon: ChartNoAxesCombined },
  { id: "risk", name: "Risk & security", summary: "Position size, diversification and safe accounts.", icon: ShieldCheck },
  { id: "ai", name: "AI & automated trading", summary: "What models predict, and how to keep them in check.", icon: Bot },
  { id: "derivatives", name: "Options & derivatives", summary: "Calls, puts, futures and hedging.", icon: GitBranch },
  { id: "defi", name: "DeFi & tokenisation", summary: "Smart contracts and real assets as tokens.", icon: Layers },
];

export const topicOf = (id: string | undefined) => TOPIC_LIST.find((topic) => topic.id === id);

export const LESSON_LEVELS: { id: LessonLevel; label: string }[] = [
  { id: "beginner", label: "Beginner" },
  { id: "intermediate", label: "Intermediate" },
  { id: "advanced", label: "Advanced" },
];

/** The look of each level. Names and points come from the server. */
export const LEVEL_LOOKS: { icon: LucideIcon; text: string }[] = [
  { icon: Compass, text: "Find your way: words, orders and the first charts." },
  { icon: Cog, text: "Put the basics to work, one lesson a day." },
  { icon: Gem, text: "Go deeper in the topics that matter to you." },
  { icon: ChessKnight, text: "Think in scenarios, and protect what you hold." },
  { icon: Crown, text: "Finish the road and ask for your reward." },
];

export const count = (value: number, word: string) => `${value} ${word}${value === 1 ? "" : "s"}`;
