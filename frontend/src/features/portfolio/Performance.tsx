import { useCallback, useMemo, useState } from "react";
import { FormMessage } from "../../lib/forms";
import { Chart } from "../market/Chart";
import { formatDate } from "../market/format";
import { usePortfolioData, type PerformancePoint } from "./api";
import { money } from "./format";

export function Performance({ id, marketTime }: { id: number; marketTime: string }) {
  const { data, error, isPending } = usePortfolioData<PerformancePoint[]>(id, "/performance", marketTime);
  const [hovered, setHovered] = useState<string | null>(null);
  const onHover = useCallback((date: string | null) => setHovered(date), []);
  const lines = useMemo(() => {
    const line = (date: string, value: number) =>
      ({ date, open: value, high: value, low: value, close: value, volume: null });
    return {
      value: (data ?? []).map((point) => line(point.date, point.value)),
      benchmark: (data ?? []).flatMap((point) => (point.benchmark === null ? [] : [line(point.date, point.benchmark)])),
    };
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
        {formatDate(shown.date)}: <span className="key key-value" /> portfolio {money(shown.value)}
        {shown.benchmark !== null && <>, <span className="key key-benchmark" /> S&amp;P 500 fund {money(shown.benchmark)}</>}
      </p>
      <Chart
        label="Value of the portfolio, compared with the same money invested in the S&P 500 fund"
        bars={lines.value} comparison={lines.benchmark} kind="line" digits={0} height={260}
        period={`${id} ${data.length}`} onHover={onHover}
      />
      <p className="muted">
        One point at each market day. The grey line shows the same starting money invested in the S&amp;P 500 fund (SPY).
      </p>
    </>
  );
}
