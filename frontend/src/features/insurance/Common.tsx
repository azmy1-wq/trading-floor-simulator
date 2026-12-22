import type { ReactNode } from "react";
import { NavLink } from "react-router";
import { FormMessage } from "../../lib/forms";
import { useOverview, whole, type Overview } from "./api";

export function Tabs() {
  return (
    <nav aria-label="Insurance">
      <NavLink to="/insurance" end>Models and products</NavLink>
      <NavLink to="/insurance/quotes">Premium of a driver</NavLink>
      <NavLink to="/insurance/reserves">Claims reserves</NavLink>
    </nav>
  );
}

/** Title, menu and source of the data, around the content of each page. */
export function InsurancePage({ intro, children }: { intro: string; children: (overview: Overview) => ReactNode }) {
  const { data, error, isPending } = useOverview();
  return (
    <section>
      <h1>Insurance</h1>
      <Tabs />
      <p className="muted">{intro}</p>
      {isPending && <p role="status">Loading…</p>}
      <FormMessage error={error} />
      {data && children(data)}
    </section>
  );
}

export function DataNote({ data }: { data: Overview["data"] }) {
  if (!data) {
    return <p role="status">The insurance contracts are being downloaded. This takes a minute or two at the first start.</p>;
  }
  return (
    <p className={data.is_synthetic ? "notice" : "muted"}>
      {data.is_synthetic && "OpenML could not be reached. The contracts are invented: use the results only to see how the tool works. "}
      Data: {data.description}. {whole(data.contracts)} contracts, {whole(data.claims)} paid claims.
    </p>
  );
}
