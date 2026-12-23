import { useState } from "react";
import { FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { money, percent } from "../portfolio/format";
import { usePage, type UserPerformance } from "./api";
import { moment, Pager, SupervisionFrame } from "./Common";

const SORTS = { return: "Best return", orders: "Most orders", learning: "Most learning", name: "Username" };

function Row({ user }: { user: UserPerformance }) {
  return (
    <tr>
      <th scope="row">{user.username} {user.status === "locked" && <span className="badge badge-bad">locked</span>}</th>
      <td className="nowrap">{user.last_seen ? moment(user.last_seen) : "Never"}</td>
      <td className="number">{user.total_value === null ? "No portfolio" : money(user.total_value)}</td>
      <td className="number">{user.total_return === null ? "" : percent(user.total_return)}</td>
      <td className="number">{user.orders} ({user.refused_orders})</td>
      <td className="number">{user.lessons} / {user.quizzes_passed} / {user.exercises_passed}</td>
      <td className="news-cell">
        {user.portfolios.length > 0 && (
          <details>
            <summary>{user.portfolios.length} {user.portfolios.length === 1 ? "portfolio" : "portfolios"}</summary>
            <ul>
              {user.portfolios.map((portfolio, index) => (
                <li key={index}>
                  {portfolio.name}{portfolio.purpose !== "personal" && ` (${portfolio.purpose})`}: {money(portfolio.total_value)}, {percent(portfolio.total_return)}
                </li>
              ))}
            </ul>
          </details>
        )}
      </td>
    </tr>
  );
}

export function PerformancePage() {
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState("return");
  const [offset, setOffset] = useState(0);
  const { data, error, isPending } = usePage<UserPerformance>("performance", { search, sort }, offset);
  return (
    <SupervisionFrame
      title="Performance of users"
      description="Value and return add up the personal portfolios of each user, at current prices. The details also show the portfolios of the agent, the exercises and the challenges."
    >
      <div className="row">
        <label className="field">
          <span>Search by username</span>
          <input type="search" value={search} onChange={(event) => { setSearch(event.target.value); setOffset(0); }} />
        </label>
        <label className="field">
          <span>Order</span>
          <select value={sort} onChange={(event) => { setSort(event.target.value); setOffset(0); }}>
            {Object.entries(SORTS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
      </div>
      {isPending && <Loading />}
      <FormMessage error={error} />
      {data && (
        <>
          <div className="scroll spaced">
            <table>
              <thead>
                <tr>
                  <th scope="col">User</th>
                  <th scope="col">Last session</th>
                  <th scope="col" className="number">Value</th>
                  <th scope="col" className="number">Return</th>
                  <th scope="col" className="number">Orders (refused)</th>
                  <th scope="col" className="number">Lessons / quizzes / exercises</th>
                  <th scope="col">Details</th>
                </tr>
              </thead>
              <tbody>{data.items.map((user) => <Row key={user.id} user={user} />)}</tbody>
            </table>
          </div>
          <Pager total={data.total} offset={offset} onMove={setOffset} />
        </>
      )}
    </SupervisionFrame>
  );
}
