import { FormMessage } from "../../lib/forms";
import { ConfirmButton, Empty, Failure, Loading } from "../../lib/ui";
import { useAcademyChange, useClaims } from "../academy/api";
import { moment } from "../learning/api";
import { money } from "../portfolio/format";
import { ContentFrame } from "./ContentPage";

const STATUS = {
  pending: { label: "Waiting", tone: "badge-warn" },
  paid: { label: "Credited", tone: "badge-good" },
  refused: { label: "Refused", tone: "badge-bad" },
};

export function ClaimsPage() {
  const { data, error, isPending, refetch } = useClaims();
  const decide = useAcademyChange();
  const send = (id: number, decision: "pay" | "refuse") => decide.mutate({ path: `/admin/rewards/claims/${id}`, body: { decision } });
  return (
    <ContentFrame title="Reward claims">
      <p>An approved request credits the demo card. No real money moves.</p>
      <FormMessage error={decide.error} />
      {isPending && <Loading />}
      {!data && <Failure error={error} onRetry={() => void refetch()} />}
      {data?.length === 0 && <Empty title="No request yet">Learners can ask once they reach the points of the reward.</Empty>}
      {data && data.length > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">User</th><th scope="col" className="number">Points</th><th scope="col" className="number">Amount</th>
                <th scope="col">Asked on</th><th scope="col">Status</th><th scope="col">Decision</th>
              </tr>
            </thead>
            <tbody>
              {data.map((claim) => (
                <tr key={claim.id}>
                  <th scope="row">{claim.username}</th>
                  <td className="number">{claim.points}</td>
                  <td className="number">{money(claim.amount)}</td>
                  <td className="nowrap">{moment(claim.created_at)}</td>
                  <td><span className={`badge ${STATUS[claim.status].tone}`}>{STATUS[claim.status].label}</span></td>
                  <td>
                    {claim.status === "pending" ? (
                      <span className="row-actions">
                        <button type="button" aria-label={`Approve ${claim.username}`} disabled={decide.isPending} onClick={() => send(claim.id, "pay")}>Approve</button>
                        <ConfirmButton label="Refuse" name={`Refuse ${claim.username}`} question={`Refuse the request of ${claim.username}?`} disabled={decide.isPending} onConfirm={() => send(claim.id, "refuse")}>
                          Nothing is credited. The user keeps the points and can ask again.
                        </ConfirmButton>
                      </span>
                    ) : claim.decided_at && moment(claim.decided_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </ContentFrame>
  );
}
