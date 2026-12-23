import type { ReactNode } from "react";
import { FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { useOverview, whole, type Overview } from "./api";

/** Title, menu and source of the data, around the content of each page. */
export function InsurancePage({ intro, children }: { intro: string; children: (overview: Overview) => ReactNode }) {
  const { data, error, isPending } = useOverview();
  return (
    <section>
      <h1>Insurance</h1>
      <p className="muted">{intro}</p>
      {isPending && <Loading />}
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
