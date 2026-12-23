import { Link, useParams } from "react-router";
import { FormMessage } from "../../lib/forms";
import { Empty, Loading, Panel } from "../../lib/ui";
import { percent } from "../portfolio/format";
import { rememberPortfolio } from "../portfolio/PortfolioGate";
import { moment, useChallenge, useChallenges, useLearningChange, type Challenge, type ChallengeDetail } from "./api";
import { LearnFrame } from "./LearnPage";

export const STATUS = {
  upcoming: { label: "Not started", tone: "" },
  running: { label: "Open", tone: "badge-good" },
  finished: { label: "Finished", tone: "" },
};

function dates({ status, starts_at, ends_at }: Challenge): string {
  if (status === "upcoming") return `Starts on ${moment(starts_at)}`;
  return `${status === "running" ? "Ends" : "Ended"} on ${moment(ends_at)}`;
}

export function ChallengesPage() {
  const { data, error, isPending } = useChallenges();
  return (
    <LearnFrame title="Challenges" description="Everybody starts with the same virtual money, in a separate portfolio. The best return at the end wins.">
      {isPending && <Loading />}
      <FormMessage error={error} />
      {data?.length === 0 && <Empty title="No challenge yet">An administrator can create one.</Empty>}
      <div className="cards">
        {data?.map((challenge) => (
          <article key={challenge.id} className="card" aria-label={challenge.title}>
            <h2><Link to={`/learn/challenges/${challenge.id}`}>{challenge.title}</Link></h2>
            <p>
              <span className={`badge ${STATUS[challenge.status].tone}`}>{STATUS[challenge.status].label}</span>{" "}
              {challenge.has_joined && <span className="badge">You take part</span>}
            </p>
            <p>{challenge.description}</p>
            <p className="muted">
              {dates(challenge)}. {challenge.participants} {challenge.participants === 1 ? "participant" : "participants"}.
            </p>
          </article>
        ))}
      </div>
    </LearnFrame>
  );
}

function Detail({ challenge }: { challenge: ChallengeDetail }) {
  const join = useLearningChange<ChallengeDetail>();
  const { portfolio_id: portfolio } = challenge;
  return (
    <Panel title="Rules and ranking">
      <p><span className={`badge ${STATUS[challenge.status].tone}`}>{STATUS[challenge.status].label}</span></p>
      <p>{challenge.description}</p>
      <p className="muted">{dates(challenge)}. You can join until the end, but you cannot start again after a bad beginning.</p>
      <FormMessage error={join.error} />
      {challenge.status === "running" && !challenge.has_joined && (
        <button
          type="button" disabled={join.isPending}
          onClick={() =>
            join.mutate({ path: `/challenges/${challenge.id}/join` }, {
              onSuccess: ({ portfolio_id }) => { if (portfolio_id !== null) rememberPortfolio(portfolio_id); },
            })
          }
        >
          Join the challenge
        </button>
      )}
      {portfolio !== null && (
        <p>
          Place your orders on the <Link to="/trade" onClick={() => rememberPortfolio(portfolio)}>Trading</Link> page with your portfolio
          “Challenge: {challenge.title}”, and follow it on the{" "}
          <Link to="/portfolio" onClick={() => rememberPortfolio(portfolio)}>Portfolio</Link> page.
        </p>
      )}
      <h3>{challenge.status === "finished" ? "Final ranking" : "Ranking now"}</h3>
      {challenge.ranking.length === 0 ? <p>Nobody takes part yet.</p> : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Rank</th>
                <th scope="col">Participant</th>
                <th scope="col" className="number">Return</th>
              </tr>
            </thead>
            <tbody>
              {challenge.ranking.map(({ rank, username, total_return, is_me }) => (
                <tr key={username}>
                  <td>{rank}</td>
                  <th scope="row">{username} {is_me && <span className="badge badge-good">You</span>}</th>
                  <td className="number">{percent(total_return, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="muted">Equal returns share the same rank. When the challenge ends, its portfolios are closed.</p>
    </Panel>
  );
}

export function ChallengePage() {
  const { data, error, isPending } = useChallenge(Number(useParams().id));
  return (
    <LearnFrame title={data?.title ?? "Challenge"}>
      <p><Link to="/learn/challenges">All challenges</Link></p>
      {isPending && <Loading />}
      <FormMessage error={error} />
      {data && <Detail challenge={data} />}
    </LearnFrame>
  );
}
