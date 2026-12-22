export interface Tone {
  label: "positive" | "neutral" | "negative";
  score: number;
  words: { text: string; sign: 1 | -1 }[];
}

const STYLES = { positive: "badge badge-good", neutral: "badge", negative: "badge badge-bad" };
const NAMES = { positive: "Positive", neutral: "Neutral", negative: "Negative" };

/** The tone of an article and the words that gave it. */
export function ToneBadge({ tone }: { tone: Tone }) {
  const list = (sign: number) => tone.words.filter((word) => word.sign === sign).map((word) => word.text).join(", ");
  const [good, bad] = [list(1), list(-1)];
  return (
    <span>
      <span className={STYLES[tone.label]}>{NAMES[tone.label]}</span>
      {good && ` + ${good}`}
      {bad && ` − ${bad}`}
    </span>
  );
}
