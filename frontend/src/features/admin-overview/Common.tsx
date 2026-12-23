import type { ReactNode } from "react";
import { Page } from "../../lib/ui";
import { PAGE } from "./api";

export function SupervisionFrame({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  return (
    <Page title={title} description={description}>{children}</Page>
  );
}

export const moment = (value: string) =>
  new Date(value).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });

export function Pager({ total, offset, onMove }: { total: number; offset: number; onMove: (offset: number) => void }) {
  return (
    <div className="actions">
      <button type="button" className="secondary" disabled={offset === 0} onClick={() => onMove(Math.max(0, offset - PAGE))}>Previous</button>
      <span>{total === 0 ? "Nothing to show" : `${offset + 1} to ${Math.min(offset + PAGE, total)} of ${total}`}</span>
      <button type="button" className="secondary" disabled={offset + PAGE >= total} onClick={() => onMove(offset + PAGE)}>Next</button>
    </div>
  );
}
