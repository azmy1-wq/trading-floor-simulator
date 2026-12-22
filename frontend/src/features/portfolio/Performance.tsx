import { useCallback, useMemo, useState } from "react";
import { FormMessage } from "../../lib/forms";
import { Chart, Key, type Line } from "../market/Chart";
import { formatDate } from "../market/format";
import { usePortfolioData, type PerformancePoint } from "./api";
import { money } from "./format";

export function Performance({ id, marketTime }: { id: number; marketTime: string }) {
  const { data, error, isPending } = usePortfolioData<PerformancePoint[]>(id, "/performance", marketTime);
  const [hovered, setHovered] = useState<string | null>(null);
  const onHover = useCallback((date: string | null) => setHovered(date), []);
  const lines = useMemo<Line[]>(() => {
    const points = data ?? [];
    return [
      { tone: "grey", points: points.flatMap(({ date, benchmark }) => (benchmark === null ? [] : [{ date, value: benchmark }])) },
      { tone: "blue", points },
    ];
  }, [data]);

  if (isPending) return <p role="status">Loading…</p>;
  const shown = data?.find(({ date }) => date === hovered) ?? data?.at(-1);
  if (!shown || !data || data.length < 2) {
    return (
      <>
        <FormMessage error={error} />
        {data && <p>The curve starts after two market days. A market day lasts about two minutes.</p>}
      </>
    );
  }
  return (
    <>
      <p className="legend">
        {formatDate(shown.date)}: <Key tone="blue" /> portfolio {money(shown.value)}
        {shown.benchmark !== null && <>, <Key tone="grey" /> S&amp;P 500 fund {money(shown.benchmark)}</>}
      </p>
      <Chart
        label="Value of the portfolio, compared with the same money invested in the S&P 500 fund"
        lines={lines} digits={0} height={260}
        period={`${id} ${data.length}`} onHover={onHover}
      />
      <p className="muted">
        One point at each market day. The grey line shows the same starting money invested in the S&amp;P 500 fund (SPY).
      </p>
    </>
  );
}
