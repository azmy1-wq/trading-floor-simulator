import { useCallback, useMemo, useState } from "react";
import { Empty, Failure, Loading } from "../../lib/ui";
import { Chart, Key, type Line } from "../market/Chart";
import { PeriodPicker } from "../market/PeriodPicker";
import { moment } from "../market/PriceChart";
import { usePortfolioData, type PerformancePoint } from "./api";
import { Gain, money, percent } from "./format";

const since = (points: PerformancePoint[], days: number): PerformancePoint[] => {
  const last = points.at(-1);
  if (!last) return points;
  const start = new Date(Date.parse(`${last.date}T00:00:00Z`) - days * 86_400_000).toISOString().slice(0, 10);
  return points.filter(({ date }) => date >= start);
};

/** Value of the portfolio over a chosen period, next to the same money in the S&P 500 fund. */
export function Performance({ id, marketTime, height = 280 }: { id: number; marketTime: string; height?: number }) {
  const [chosen, setChosen] = useState<number | null>(null);
  const all = usePortfolioData<PerformancePoint[]>(id, "/performance", marketTime);
  // A new portfolio has no finished day to draw yet, so its curve starts with the current day.
  const days = chosen ?? (all.data && all.data.length < 2 ? 1 : 2500);
  const isDay = days === 1;
  const session = usePortfolioData<{ time: string; value: number }[]>(id, "/intraday", marketTime, isDay);
  const [hovered, setHovered] = useState<string | null>(null);
  const onHover = useCallback((date: string | null) => setHovered(date), []);

  const points = useMemo<PerformancePoint[]>(
    () => (isDay ? (session.data ?? []).map(({ time, value }) => ({ date: time, value, benchmark: null })) : since(all.data ?? [], days)),
    [isDay, session.data, all.data, days],
  );
  const lines = useMemo<Line[]>(() => {
    const own: Line = { tone: "blue", points };
    const fund = points.flatMap(({ date, benchmark }) => (benchmark === null ? [] : [{ date, value: benchmark }]));
    return isDay ? [own] : [{ tone: "grey", points: fund }, own];
  }, [points, isDay]);

  const query = isDay ? session : all;
  const first = points[0];
  const shown = points.find(({ date }) => date === hovered) ?? points.at(-1);
  return (
    <>
      <div className="toolbar">
        <PeriodPicker value={days} onChange={setChosen} />
        {first && shown && points.length > 1 && (
          <span className="number"><Gain value={shown.value - first.value} /> ({percent(shown.value / first.value - 1, 2)})</span>
        )}
      </div>
      {query.isPending && <Loading />}
      {!query.data && <Failure error={query.error} onRetry={() => void query.refetch()} />}
      {query.data && points.length < 2 && (
        <Empty title="The curve starts soon">
          {isDay ? "It needs at least two updates of the market." : "It needs two market days. A market day lasts about two minutes."}
        </Empty>
      )}
      {shown && points.length > 1 && (
        <>
          <p className="legend">
            {moment(shown.date)}: <Key tone="blue" /> portfolio {money(shown.value)}
            {shown.benchmark !== null && <>, <Key tone="grey" /> S&amp;P 500 fund {money(shown.benchmark)}</>}
          </p>
          <Chart
            label="Value of the portfolio, compared with the same money invested in the S&P 500 fund"
            lines={lines} area digits={0} height={height} logo={false}
            period={`${id} ${days} ${points.length}`} onHover={onHover}
          />
        </>
      )}
    </>
  );
}

/** Gain or loss of each market day. */
export function DailyResults({ id, marketTime, height = 200 }: { id: number; marketTime: string; height?: number }) {
  const { data, error, isPending, refetch } = usePortfolioData<PerformancePoint[]>(id, "/performance", marketTime);
  const [hovered, setHovered] = useState<string | null>(null);
  const onHover = useCallback((date: string | null) => setHovered(date), []);
  const columns = useMemo(
    () => (data ?? []).slice(1).map(({ date, value }, index) => ({ date, value: Math.round((value - (data?.[index]?.value ?? value)) * 100) / 100 })),
    [data],
  );
  if (isPending) return <Loading />;
  if (!data) return <Failure error={error} onRetry={() => void refetch()} />;
  const shown = columns.find(({ date }) => date === hovered) ?? columns.at(-1);
  if (!shown) return <Empty title="No finished day yet">The result of each market day appears here.</Empty>;
  return (
    <>
      <p className="legend">{moment(shown.date)}: <Gain value={shown.value} /></p>
      <Chart label="Gain or loss of each market day" columns={columns} digits={0} height={height} logo={false} period={`${id} ${columns.length}`} onHover={onHover} />
    </>
  );
}
