import { Loading, Page } from "../../lib/ui";
import { useReadiness } from "./api";

function Row({ label, ok, detail }: { label: string; ok: boolean; detail: string }) {
  return (
    <tr>
      <th scope="row">{label}</th>
      <td>
        <span className={ok ? "badge badge-good" : "badge badge-bad"}>{ok ? "Working" : "Problem"}</span>
      </td>
      <td>{detail}</td>
    </tr>
  );
}

export function SystemPage() {
  const { data, error, isPending } = useReadiness();

  if (isPending) return <Loading label="Checking the platform…" />;

  const current = data?.schema_version ?? "none";
  const expected = data?.expected_schema_version ?? "unknown";
  return (
    <Page title="System status" description="Checked every 10 seconds.">
      <div className="scroll"><table>
        <thead>
          <tr>
            <th scope="col">Component</th>
            <th scope="col">State</th>
            <th scope="col">Detail</th>
          </tr>
        </thead>
        <tbody>
          <Row label="API" ok={!error} detail={error ? error.message : "Answering"} />
          {!error && data && (
            <>
              <Row
                label="Database"
                ok={data.database === "connected"}
                detail={data.database === "connected" ? "Connected" : "Cannot be reached"}
              />
              {data.database === "connected" && (
                <Row
                  label="Database schema"
                  ok={current === expected}
                  detail={`Version ${current}, expected ${expected}`}
                />
              )}
              {data.database === "connected" && (
                <Row
                  label="Worker"
                  ok={data.worker === "running"}
                  detail={data.worker === "running" ? "Collecting data and playing the market" : "Not running: prices do not move"}
                />
              )}
            </>
          )}
        </tbody>
      </table></div>
    </Page>
  );
}
