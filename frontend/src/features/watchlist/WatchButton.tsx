import { Star } from "lucide-react";
import { useWatch, useWatchlist } from "./api";

/** Adds an asset to the watchlist, or removes it. The star is full once the server has saved it. */
export function WatchButton({ symbol, text = false }: { symbol: string; text?: boolean }) {
  const { data } = useWatchlist();
  const watch = useWatch();
  const followed = data?.includes(symbol) ?? false;
  const label = followed ? `Remove ${symbol} from the watchlist` : `Add ${symbol} to the watchlist`;
  return (
    <>
      <button
        type="button" data-guide={text ? "watch" : undefined} className={text ? "secondary star" : "ghost icon star"} aria-label={label} title={label} aria-pressed={followed}
        disabled={!data || watch.isPending} onClick={() => watch.mutate({ symbol, follow: !followed })}
      >
        <Star size={16} /> {text && (followed ? "In your watchlist" : "Add to watchlist")}
      </button>
      {watch.error && <span role="alert" className="message-bad">{watch.error.message}</span>}
    </>
  );
}
