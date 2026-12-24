import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { AuthProvider } from "./features/auth/AuthContext";
import type { Progress } from "./features/guide/api";
import { place } from "./features/guide/Bubble";
import { MISSIONS, smallQuantity, type World } from "./features/guide/missions";
import { forgetSignals } from "./features/guide/signals";
import { WORDS } from "./features/guide/words";
import { api, setAccessToken } from "./lib/api";
import { startInstall } from "./lib/install";
import { routes } from "./routes";

// The test browser cannot draw. The mock keeps what the chart receives, except empty lines.
const drawn = vi.hoisted(() => ({ candles: [] as unknown[], line: [] as unknown[], columns: [] as unknown[] }));
vi.mock("lightweight-charts", () => {
  const series = (kind: "candles" | "line" | "columns") => ({
    setData: (data: unknown[]) => { if (data.length > 0) drawn[kind] = data; },
    createPriceLine: () => undefined,
  });
  return {
    CandlestickSeries: "candles",
    LineSeries: "line",
    AreaSeries: "line",
    HistogramSeries: "columns",
    createChart: () => ({
      addSeries: series,
      priceScale: () => ({ applyOptions: () => undefined }),
      subscribeCrosshairMove: () => undefined,
      timeScale: () => ({ fitContent: () => undefined, subscribeSizeChange: () => undefined }),
      remove: () => undefined,
    }),
  };
});

/** Fake live channel: the test decides when the server sends a message. */
class FakeSocket {
  static last: FakeSocket;
  sent: string[] = [];
  onopen?: () => void;
  onmessage?: (event: { data: string }) => void;
  onclose?: () => void;
  constructor(readonly url: string) {
    FakeSocket.last = this;
  }
  send(message: string) {
    this.sent.push(message);
  }
  close() {}
}

type Answer = [status: number, body: unknown];
type Server = Record<string, Answer | (() => Answer)>;

const user = {
  id: 1, username: "sami", email: "sami@example.com", full_name: null,
  experience_level: "beginner", role: "user", permissions: ["parameters.read"],
  interests: [], starting_capital: null, is_onboarded: true, created_at: "2026-12-22T10:00:00Z",
};
const signedIn = { access_token: "token", user };
const signedOut: Answer = [401, { error: { code: "unauthorized", message: "Session ended" } }];
const asSupervisor: Answer = [200, { access_token: "token", user: { ...user, permissions: ["platform.supervise"] } }];
const ready = {
  status: "ok", database: "connected", schema_version: "0003", expected_schema_version: "0003",
  worker: "running",
};
const parameters = [
  { key: "trading.initial_cash", value: "100000.00", description: "Starting cash", updated_at: "" },
  { key: "trading.max_initial_cash", value: "1000000", description: "Largest starting cash", updated_at: "" },
  { key: "market.replay_days", value: "250", description: "Days replayed", updated_at: "" },
  { key: "trading.commission_rate", value: "0.0010", description: "Commission", updated_at: "" },
];

/** Fake server: "METHOD /path" gives the answer. */
function serve(server: Server) {
  const calls = vi.fn(async (url: string, init?: RequestInit) => {
    const route = `${init?.method ?? "GET"} ${url.replace("/api/v1", "")}`;
    const answer = server[route];
    if (!answer) throw new TypeError(`No answer for ${route}`);
    const [status, body] = typeof answer === "function" ? answer() : answer;
    return new Response(JSON.stringify(body), { status });
  });
  vi.stubGlobal("fetch", calls);
  return calls;
}

function open(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <AuthProvider>
        <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
      </AuthProvider>
    </QueryClientProvider>,
  );
}

beforeEach(() => vi.stubGlobal("WebSocket", FakeSocket));

afterEach(() => {
  cleanup();
  setAccessToken(null);
  localStorage.clear();
  vi.unstubAllGlobals();
});

test("shows a healthy platform to an administrator", async () => {
  serve({ "POST /auth/refresh": asSupervisor, "GET /health/ready": [200, ready] });
  open("/system");
  expect(await screen.findAllByText("Working")).toHaveLength(4);
});

test("reports an unreachable database while the API answers", async () => {
  serve({
    "POST /auth/refresh": asSupervisor,
    "GET /health/ready": [503, { ...ready, status: "unavailable", database: "unreachable" }],
  });
  open("/system");
  expect(await screen.findByText("Cannot be reached")).toBeInTheDocument();
  expect(screen.getAllByText("Working")).toHaveLength(1);
});

test("reports an unreachable server on the sign-in page", async () => {
  serve({});
  open("/profile");
  expect(await screen.findByText("The server cannot be reached.")).toBeInTheDocument();
});

test("phones get shortcuts that follow the permissions, and the menu", async () => {
  serve({ "POST /auth/refresh": asSupervisor, "GET /health/ready": [200, ready] });
  open("/admin/system");
  const bar = within(await screen.findByRole("navigation", { name: "Shortcuts" }));
  expect(bar.queryByRole("link", { name: "Trading" })).not.toBeInTheDocument();
  fireEvent.click(bar.getByRole("button", { name: "Menu" }));
  expect(screen.getByRole("complementary", { name: "Sections" })).toHaveClass("sidebar-open");
});

test("offers the installation when the browser allows it", async () => {
  serve({ "POST /auth/refresh": [200, signedIn] });
  open("/profile");
  startInstall();
  const prompt = vi.fn(async () => undefined);
  fireEvent.click(await screen.findByRole("button", { name: "Your account" }));
  expect(screen.queryByRole("button", { name: "Install the app" })).not.toBeInTheDocument();
  act(() => void window.dispatchEvent(Object.assign(new Event("beforeinstallprompt"), { prompt })));
  fireEvent.click(screen.getByRole("button", { name: "Install the app" }));
  expect(prompt).toHaveBeenCalledOnce();
  expect(screen.queryByRole("button", { name: "Install the app" })).not.toBeInTheDocument();
});

test("the film next to the sign-in form starts without sound", async () => {
  const play = vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue();
  serve({ "POST /auth/refresh": signedOut });
  open("/sign-in");
  const film = await screen.findByLabelText<HTMLVideoElement>(/^Film of the platform/);
  expect(film.muted).toBe(true);
  film.currentTime = 12;
  fireEvent.click(screen.getByRole("button", { name: "Turn the sound on" }));
  expect(film.muted).toBe(false);
  expect(film.currentTime).toBe(0);
  expect(play).toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Turn the sound off" }));
  expect(film.muted).toBe(true);
  play.mockRestore();
});

test("asks to sign in, then returns to the requested screen", async () => {
  serve({
    "POST /auth/refresh": signedOut,
    "POST /auth/sign-in": [200, signedIn],
    "GET /parameters": [200, parameters],
  });
  open("/parameters");
  fireEvent.change(await screen.findByLabelText("Email"), { target: { value: "sami@example.com" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "a long password" } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByText("$100,000.00")).toBeInTheDocument();
  expect(screen.getByText("$1,000,000.00")).toBeInTheDocument();
  expect(screen.getByText("0.1%")).toBeInTheDocument();
  expect(screen.getByText("250")).toBeInTheDocument();
});

test("hides administration from a basic user", async () => {
  serve({ "POST /auth/refresh": [200, signedIn] });
  open("/admin/users");
  expect(await screen.findByText("Access refused")).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Users" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Your account" }));
  expect(await screen.findByRole("link", { name: "Profile and preferences" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Administration" })).not.toBeInTheDocument();
});

test("an administrator edits a rate in percent", async () => {
  const admin = { ...user, permissions: ["parameters.read", "parameters.manage"] };
  const calls = serve({
    "POST /auth/refresh": [200, { access_token: "token", user: admin }],
    "GET /parameters": [200, parameters],
    "PUT /parameters/trading.commission_rate": [200, { ...parameters[3], value: "0.0025" }],
  });
  open("/parameters");
  fireEvent.click(await screen.findByRole("button", { name: "Edit: Commission" }));
  const input = screen.getByLabelText("Commission (%)");
  expect(input).toHaveValue(0.1);
  fireEvent.change(input, { target: { value: "0.25" } });
  fireEvent.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() => expect(screen.queryByRole("button", { name: "Save" })).not.toBeInTheDocument());
  const put = calls.mock.calls.find(([, init]) => init?.method === "PUT");
  expect(put?.[1]?.body).toBe(JSON.stringify({ value: "0.0025" }));
});

test("renews an expired session once for simultaneous requests", async () => {
  let renewals = 0;
  let expired = false;
  const calls = serve({
    "POST /auth/refresh": () => {
      renewals += 1;
      expired = false;
      return [200, signedIn];
    },
    "GET /health/ready": [200, ready],
    "GET /one": () => (expired ? signedOut : [200, 1]),
    "GET /two": () => (expired ? signedOut : [200, 2]),
  });
  open("/profile");
  await screen.findByText("Your profile");
  renewals = 0;
  expired = true;
  expect(await Promise.all([api("/one"), api("/two")])).toEqual([1, 2]);
  expect(renewals).toBe(1);
  expect(calls).toHaveBeenCalled();
});

test("shows a message for an unknown address", async () => {
  serve({ "POST /auth/refresh": signedOut });
  open("/nothing");
  expect(await screen.findByText("Page not found")).toBeInTheDocument();
});

const apple = {
  symbol: "AAPL", name: "Apple", asset_class: "stock", sector: "Technology", currency: "USD", unit: "share",
  price: 102, previous_close: 100, change_percent: 2, day_open: 101, day_high: 103, day_low: 100.5,
  is_trading: true, source: "yahoo",
};
const market = { clock: { market_time: "2026-01-06T10:00:00", status: "running" }, quotes: [apple] };
const trader = { ...user, permissions: ["market.read"] };
const asTrader: Answer = [200, { access_token: "token", user: trader }];

test("the markets page follows live prices without reloading", async () => {
  const calls = serve({ "POST /auth/refresh": asTrader, "GET /market": [200, market], "GET /watchlist": [200, []] });
  open("/market");
  expect(await screen.findByText("102.00")).toBeInTheDocument();
  expect(screen.getAllByText("▲ +2.00%")[0]).toBeInTheDocument();
  expect(FakeSocket.last.url).not.toContain("token");
  FakeSocket.last.onopen?.();
  expect(FakeSocket.last.sent).toEqual(["token"]);

  const requests = calls.mock.calls.length;
  const lower = { ...apple, price: 99, change_percent: -1, source: "simulated" };
  act(() => FakeSocket.last.onmessage?.({ data: JSON.stringify({ ...market, quotes: [lower] }) }));
  expect(await screen.findByText("99.00")).toBeInTheDocument();
  expect(screen.getAllByText("▼ −1.00%")[0]).toBeInTheDocument();
  expect(screen.getByText("Simulated")).toBeInTheDocument();
  expect(calls.mock.calls).toHaveLength(requests);
});

const point = {
  date: "2026-01-06", average_20: 101, average_50: 99, average_200: null, band_low: 95, band_high: 107,
  rsi: 74, macd: 1.5, macd_signal: 1.2, true_range: 2.04,
};
const analysis = {
  points: [point],
  ratios: {
    period_end: "2025-09-30", source: "yahoo", price_earnings: 34, price_book: null, return_on_equity: 1.5,
    debt_to_equity: 1.2, net_margin: 0.25, revenue_growth: -0.03,
  },
};

test("draws the stored prices and updates the current day", async () => {
  const day = (date: string, close: number) => ({ date, open: 100, high: 105, low: 95, close, volume: 1 });
  serve({
    "POST /auth/refresh": asTrader,
    "GET /market": [200, market],
    "GET /market/assets/AAPL": [200, { quote: apple, bond: null, accounts: [] }],
    "GET /market/assets/AAPL/bars?days=182": [200, [day("2026-01-05", 100), day("2026-01-06", 101)]],
    "GET /market/assets/AAPL/analysis?days=182": [200, analysis],
    "GET /news?limit=20&offset=0&symbol=AAPL": [200, []],
  });
  open("/market/AAPL");
  const past = { time: "2026-01-05", open: 100, high: 105, low: 95, close: 100 };
  const now = { time: "2026-01-06", open: 101, high: 103, low: 100.5, close: 102 };
  await waitFor(() => expect(drawn.candles).toEqual([past, now]));
  const next = { ...market, quotes: [{ ...apple, price: 104, day_high: 104 }] };
  act(() => FakeSocket.last.onmessage?.({ data: JSON.stringify(next) }));
  await waitFor(() => expect(drawn.candles).toEqual([past, { ...now, high: 104, close: 104 }]));
});

test("a data manager pauses the market", async () => {
  const manager = { ...user, permissions: ["market.read", "data.manage"] };
  const calls = serve({
    "POST /auth/refresh": [200, { access_token: "token", user: manager }],
    "GET /admin/data": [200, { clock: market.clock, worker_alive: true, assets: [], jobs: [] }],
    "POST /admin/data/replay": [200, null],
  });
  open("/admin/data");
  fireEvent.click(await screen.findByRole("button", { name: "Pause" }));
  await waitFor(() => {
    const sent = calls.mock.calls.find(([url]) => url.endsWith("/admin/data/replay"));
    expect(sent?.[1]?.body).toBe(JSON.stringify({ action: "pause" }));
  });
});

test("says that the replay is finished, and that prices are simulated", async () => {
  const over = { clock: { ...market.clock, status: "finished" }, quotes: [{ ...apple, source: "simulated" }] };
  serve({ "POST /auth/refresh": asTrader, "GET /market": [200, over], "GET /watchlist": [200, []] });
  open("/market");
  expect(await screen.findByText(/The market replay is finished/)).toHaveTextContent("An administrator can restart it.");
  expect(screen.getAllByText("Simulated prices").length).toBeGreaterThan(0);
});

const holding = {
  id: 7, symbol: "AAPL", name: "Apple", asset_class: "stock", quantity: 10, average_cost: 100.2, price: 102,
  value: 1020, unrealised_pnl: 18, realised_pnl: 0, accrued_interest: 0, stop_loss: null, take_profit: null,
  opened_at: "2026-01-05T10:00:00", closed_at: null,
};
const portfolio = {
  id: 4, name: "Main", initial_cash: 100000, cash: 98998, total_value: 100018, total_pnl: 18, total_return: 0.00018,
  day_pnl: 20, realised_pnl: 0, unrealised_pnl: 18, open_positions: [holding], closed_positions: [],
};
const investor = { ...user, permissions: ["market.read", "trading.use"] };
const withPortfolio: Server = {
  "POST /auth/refresh": [200, { access_token: "token", user: investor }],
  "GET /market": [200, market],
  "GET /portfolios": [200, [{ id: 4, name: "Main" }]],
  "GET /portfolios/4": [200, portfolio],
};
const bodies = (calls: ReturnType<typeof serve>, end: string) =>
  calls.mock.calls.filter(([url, init]) => url.endsWith(end) && init?.body).map(([, init]) => JSON.parse(String(init?.body)));

test("an account without a portfolio opens one", async () => {
  let list: unknown[] = [];
  const calls = serve({
    ...withPortfolio,
    "GET /portfolios": () => [200, list],
    "POST /portfolios": () => {
      list = [{ id: 4, name: "Main" }];
      return [201, portfolio];
    },
    "GET /users/me/dashboard": [200, { panels: ["summary"] }],
  });
  open("/dashboard");
  fireEvent.change(await screen.findByLabelText("Name of the new portfolio"), { target: { value: "Main" } });
  fireEvent.click(screen.getByRole("button", { name: "Create portfolio" }));
  expect(await screen.findByText("$100,018.00")).toBeInTheDocument();
  expect(bodies(calls, "/portfolios")).toEqual([{ name: "Main", initial_cash: null }]);
});

test("the dashboard saves the chosen panels", async () => {
  const calls = serve({
    ...withPortfolio,
    "GET /users/me/dashboard": [200, { panels: ["summary", "movers", "removed_panel"] }],
    "PUT /users/me/dashboard": [200, null],
  });
  open("/dashboard");
  expect(await screen.findByRole("region", { name: "Largest moves today" })).toBeInTheDocument();
  expect(screen.queryByRole("region", { name: "News" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Customise this page" }));
  fireEvent.click(screen.getByRole("button", { name: "Move down: Portfolio summary" }));
  await waitFor(() => expect(bodies(calls, "/dashboard")).toEqual([{ panels: ["movers", "summary"] }]));
  fireEvent.click(screen.getByRole("button", { name: "Remove: Largest moves today" }));
  await waitFor(() => expect(screen.queryByRole("region", { name: "Largest moves today" })).not.toBeInTheDocument());
});

test("the portfolio value follows the live market", async () => {
  let value = 100018;
  serve({
    ...withPortfolio,
    "GET /portfolios/4": () => [200, { ...portfolio, total_value: value }],
    "GET /portfolios/4/orders?limit=20": [200, []],
    "GET /portfolios/4/performance": [200, []],
    "GET /portfolios/4/transactions?limit=25&offset=0": [200, { total: 0, items: [] }],
  });
  open("/portfolio");
  expect(await screen.findByText("$100,018.00")).toBeInTheDocument();
  value = 100100;
  const later = { ...market, clock: { ...market.clock, market_time: "2026-01-06T10:17:00" } };
  act(() => FakeSocket.last.onmessage?.({ data: JSON.stringify(later) }));
  expect(await screen.findByText("$100,100.00")).toBeInTheDocument();
});

test("an order is checked before it is confirmed", async () => {
  const preview = {
    waiting: false, price: 102.1, amount: 510.5, accrued_interest: 0, fees: 0.51, cash_after: 98486.99,
    decision: "warn", reasons: ["AAPL is close to its limit."],
  };
  const calls = serve({
    ...withPortfolio,
    "GET /watchlist": [200, []],
    "GET /market/assets/AAPL/bars?days=182": [200, []],
    "GET /market/assets/AAPL/analysis?days=182": [200, analysis],
    "POST /portfolios/4/orders/preview": [200, preview],
    "POST /portfolios/4/orders": [201, {
      id: 1, symbol: "AAPL", side: "buy", quantity: 5, status: "filled", reasons: preview.reasons,
    }],
  });
  open("/trade/AAPL");
  fireEvent.click(await screen.findByRole("button", { name: "Review: buy AAPL" }));
  expect(screen.getByText(/Enter a quantity above 0/)).toBeInTheDocument();
  fireEvent.change(await screen.findByLabelText("Quantity"), { target: { value: "5" } });
  fireEvent.click(screen.getByRole("button", { name: "Review: buy AAPL" }));
  expect(await screen.findByText("AAPL is close to its limit.")).toBeInTheDocument();
  expect(bodies(calls, "/orders")).toEqual([]);

  // Another quantity needs another check.
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  fireEvent.change(screen.getByLabelText("Quantity"), { target: { value: "6" } });
  expect(screen.queryByRole("button", { name: "Confirm the purchase" })).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Quantity"), { target: { value: "5" } });
  fireEvent.click(screen.getByRole("button", { name: "Review: buy AAPL" }));
  fireEvent.click(await screen.findByRole("button", { name: "Confirm the purchase" }));
  expect(await screen.findByText("Done: bought 5 AAPL.")).toBeInTheDocument();
  const [order] = bodies(calls, "/orders") as Record<string, unknown>[];
  expect(order).toMatchObject({ symbol: "AAPL", side: "buy", order_type: "market", quantity: "5", limit_price: null });
  expect(order?.idempotency_key).toMatch(/^[0-9a-f-]{36}$/);
  expect(order).not.toHaveProperty("price");
});

test("explains the indicators and draws the moving averages", async () => {
  serve({
    "POST /auth/refresh": asTrader,
    "GET /market": [200, market],
    "GET /market/assets/AAPL": [200, { quote: apple, bond: null, accounts: [] }],
    "GET /market/assets/AAPL/bars?days=182": [200, []],
    "GET /market/assets/AAPL/analysis?days=182": [200, analysis],
    "GET /market/assets/AAPL/analysis?days=365": [200, analysis],
  });
  open("/market/AAPL");
  fireEvent.click(await screen.findByRole("button", { name: "Analysis" }));
  expect(await screen.findByText(/Above 70: the price rose fast/)).toBeInTheDocument();
  expect(screen.getByText(/moves by about 2.0%/)).toBeInTheDocument();
  expect(screen.getByText("34.00")).toBeInTheDocument();
  expect(screen.getByText("−3.0%")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Moving averages" }));
  expect(await screen.findByText(/20 days 101.00/)).toBeInTheDocument();
  expect(screen.getByText(/200 days n\/a/)).toBeInTheDocument();
});

test("explains why the value of a bond is above its price", async () => {
  const bond = { ...holding, symbol: "BOND2030", asset_class: "bond", price: 99.58, value: 5013.76, accrued_interest: 34.76 };
  serve({
    ...withPortfolio,
    "GET /portfolios/4": [200, { ...portfolio, open_positions: [bond] }],
    "GET /portfolios/4/orders?limit=20": [200, []],
    "GET /portfolios/4/performance": [200, []],
    "GET /portfolios/4/transactions?limit=25&offset=0": [200, { total: 0, items: [] }],
  });
  open("/portfolio");
  expect(await screen.findByText("incl. $34.76 interest")).toBeInTheDocument();
  expect(screen.getByText(/leaves out the interest earned/)).toBeInTheDocument();
});

const metrics = {
  final_value: 11000, total_return: 0.1, annual_return: 0.1, volatility: 0.2, sharpe_ratio: 0.3, max_drawdown: 0.05,
  trades: 1, winning_sales: 0, sales: 0, fees: 10, time_invested: 1,
};
const buy = { date: "2025-01-02", side: "buy", quantity: 100, price: 100.1, fees: 10, profit: null };
const summary = {
  id: 9, symbol: "AAPL", name: "Apple", asset_class: "stock", start_date: "2024-01-05", end_date: "2026-01-05",
  created_at: "2026-12-22T10:00:00Z", strategies: ["buy_and_hold", "momentum"],
};
const backtest = {
  ...summary, initial_cash: 10000, costs: { commission: 0.001, half_spread: 0.0005, slippage: 0.0005 },
  risk_free_rate: 0.04, dates: ["2025-01-02", "2025-01-03"],
  results: [
    { strategy: { type: "buy_and_hold" }, metrics, values: [10000, 11000], trades: [buy] },
    {
      strategy: { type: "momentum", lookback: 60 }, values: [10000, 10000], trades: [],
      metrics: { ...metrics, final_value: 10000, total_return: 0, sharpe_ratio: null, trades: 0 },
    },
  ],
};

test("runs chosen strategies with their settings and compares them", async () => {
  const tester = { ...user, permissions: ["market.read", "backtests.use"] };
  let saved: unknown[] = [];
  const calls = serve({
    "POST /auth/refresh": [200, { access_token: "token", user: tester }],
    "GET /market": [200, market],
    "GET /backtests": () => [200, saved],
    "POST /backtests": () => {
      saved = [summary];
      return [201, backtest];
    },
  });
  open("/strategies");
  fireEvent.click(await screen.findByRole("checkbox", { name: "RSI reversal" }));
  fireEvent.click(screen.getByRole("checkbox", { name: "Moving average crossover" }));
  fireEvent.change(screen.getByLabelText(/Compare with/), { target: { value: "60" } });
  fireEvent.click(screen.getByRole("button", { name: "Run the test" }));
  expect(await screen.findByText("Best value")).toBeInTheDocument();
  expect(bodies(calls, "/backtests")).toEqual([{
    symbol: "AAPL", start: "2024-01-05", end: "2026-01-05", initial_cash: "10000",
    strategies: [{ type: "buy_and_hold" }, { type: "momentum", lookback: 60 }],
  }]);
  expect(drawn.line).toEqual([{ time: "2025-01-02", value: 10000 }, { time: "2025-01-03", value: 10000 }]);
  expect(await screen.findByRole("link", { name: "AAPL" })).toHaveAttribute("href", "/strategies/9");
});

const trendModel = { version: 1, trained_until: "2026-01-05", horizon_days: 5, is_synthetic: false, is_useful: false };
const forecast = {
  as_of: "2026-01-05", probability: 0.56, base_probability: 0.52,
  steps: [
    { name: "rsi", value: 71.4, effect: 0.05 },
    { name: "return_5", value: -0.031, effect: -0.02 },
    ...["return_1", "return_20", "return_60", "volatility", "fear_index"].map((name) => ({ name, value: 0.1, effect: 0.002 })),
  ],
  past: [
    { as_of: "2026-01-05", probability: 0.56, actual_return: null },
    { as_of: "2025-12-29", probability: 0.56, actual_return: -0.02 },
  ],
  record: { count: 40, right_share: 0.525, up_share: 0.55 },
  model: trendModel,
};

test("explains a prediction, with its warning and its past results", async () => {
  serve({
    "POST /auth/refresh": asTrader,
    "GET /market": [200, market],
    "GET /market/assets/AAPL": [200, { quote: apple, bond: null, accounts: [] }],
    "GET /market/assets/AAPL/bars?days=182": [200, []],
    "GET /market/assets/AAPL/analysis?days=182": [200, analysis],
    "GET /news?limit=20&offset=0&symbol=AAPL": [200, []],
    "GET /predictions/AAPL": [200, forecast],
    "GET /anomalies?days=365&symbol=AAPL": [200, [
      { symbol: "AAPL", name: "Apple", date: "2025-12-01", daily_return: -0.08, move: 4.2, volume: 3.1, range: 1 },
    ]],
  });
  open("/market/AAPL");
  fireEvent.click(await screen.findByRole("button", { name: "AI prediction" }));
  expect(await screen.findByText(/probability of a rise in the 5 trading/)).toHaveTextContent("56.0%");
  expect(screen.getByText(/not better than always giving the same answer/)).toBeInTheDocument();
  expect(screen.getByText("▲ +5.0 points")).toBeInTheDocument();
  expect(screen.getByText("▼ −2.0 points")).toBeInTheDocument();
  expect(screen.queryByText("Fear index (VIX)")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Show all 7 variables" }));
  expect(screen.getByText("Fear index (VIX)")).toBeInTheDocument();
  expect(screen.getByText(/52.5% gave the right direction/)).toBeInTheDocument();
  expect(screen.getByText("Wrong")).toBeInTheDocument();
  expect(await screen.findByText("4.2 times")).toBeInTheDocument();
});

test("an administrator goes back to an earlier model", async () => {
  const scores = { accuracy: 0.51, balanced_accuracy: 0.5, roc_auc: 0.5, brier: 0.25 };
  const version = {
    algorithm: "gradient_boosting", settings: {}, trained_until: "2026-01-05", created_at: "2026-12-22T10:00:00Z", dataset: null,
    metrics: { scores: { always_same: scores, gradient_boosting: { ...scores, roc_auc: 0.531 } }, periods: [{ start: "2024-01-02", end: "2025-12-30" }] },
  };
  const answer = {
    last_training: null,
    models: [{
      code: "trend", name: "Trend prediction", description: "", importance: [{ name: "rsi", size: 0.04, loss: 0.01 }],
      versions: [{ ...version, id: 8, version: 2, status: "active" }, { ...version, id: 7, version: 1, status: "archived" }],
    }],
  };
  const calls = serve({
    "POST /auth/refresh": [200, { access_token: "token", user: { ...user, permissions: ["market.read", "models.manage"] } }],
    "GET /models": [200, answer],
    "POST /admin/models/versions/7/activate": [200, null],
  });
  open("/models");
  expect(await screen.findByText("0.531")).toBeInTheDocument();
  fireEvent.click(screen.getByText("Versions (2)"));
  fireEvent.click(screen.getByRole("button", { name: "Use version 1 of Trend prediction" }));
  await waitFor(() =>
    expect(calls).toHaveBeenCalledWith("/api/v1/admin/models/versions/7/activate", expect.objectContaining({ method: "POST" })),
  );
});

const calm = { capital_ratio: 0.15, tier1_ratio: 0.12, npl_ratio: 0.08, loss_share: 0 };
const hit = { capital_ratio: 0.09, tier1_ratio: 0.06, npl_ratio: 0.14, loss_share: 0.4 };
const makeBank = (id: number, name: string, category: string) => ({
  id, name, category, is_synthetic: true, data_source: "Invented.", fiscal_year: 2025, currency: "TND",
  figures: { total_capital: 1000 }, financing_mix: {}, estimated: [],
});
const makeRun = (id: number, bank_id: number, scenario: string, end: typeof calm) => ({
  id, bank_id, scenario, resilience_level: end === calm ? "solid" : "below_minimum",
  baseline: [calm, calm, calm, calm], stressed: [calm, calm, end, end],
  losses: { credit: end === calm ? 0 : 300, market: end === calm ? 0 : 100, margin: 0, income: 0, depositors: 0 },
  breaking_point: end === calm ? null : 0.7,
  contributions: [
    { factor: "gdp", effects: { capital_ratio: end.capital_ratio - calm.capital_ratio + 0.02, npl_ratio: 0.06 } },
    { factor: "equity_market", effects: { capital_ratio: -0.02, npl_ratio: 0 } },
  ],
});
const stressBanks = [makeBank(1, "North Bank", "conventional"), makeBank(2, "South Bank", "non_conventional")];
const badLoans = { version: 1, countries: 80, is_synthetic: false, is_useful: true, error: 1.4 };
const assumptions = { loss_given_default: 0.45, payout: 0.5, alpha: 0.3, tier1_minimum: 0.07, capital_minimum: 0.1 };
const overview = {
  banks: stressBanks, assumptions, model: badLoans,
  scenarios: [
    { id: 5, name: "Recession", description: "", origin: "predefined", is_public: true, shocks: { gdp: [4, 3, 0] } },
    { id: 6, name: "Mine", description: "", origin: "user", is_public: false, shocks: { income: [9, 0, 0] } },
  ],
};
const stressTest = {
  id: 3, created_at: "2026-12-22T10:00:00Z", banks: ["North Bank", "South Bank"], scenarios: ["Mild", "Recession"],
  assumptions, model: badLoans, bank_details: stressBanks, shocks: {},
  runs: [makeRun(1, 1, "Mild", calm), makeRun(2, 2, "Mild", calm), makeRun(3, 1, "Recession", hit), makeRun(4, 2, "Recession", calm)],
};
const stressUser: Answer = [200, { access_token: "token", user: { ...user, permissions: ["stress.use"] } }];

test("runs a stress test, then explains a result and a difference", async () => {
  const calls = serve({
    "POST /auth/refresh": stressUser,
    "GET /stress": [200, overview],
    "GET /stress/tests": [200, []],
    "POST /stress/tests": [201, stressTest],
    "GET /stress/tests/3/difference?scenario=Recession&first=1&second=non_conventional": [200, {
      first: "North Bank", second: "Average non-conventional bank", scenario: "Recession", first_impact: -0.06, second_impact: 0,
      effects: [{ group: "risk_sharing", effect: -0.08 }, { group: "partnerships", effect: 0.02 }, { group: "capital", effect: 0 }],
    }],
  });
  open("/stress");
  fireEvent.click(await screen.findByRole("button", { name: "Run the stress test" }));
  // The user's own scenario is not chosen at first.
  expect(await screen.findByRole("button", { name: "North Bank, Recession: 9.0%, Below minimum" })).toHaveAttribute("aria-pressed", "true");
  expect(bodies(calls, "/stress/tests")).toEqual([{ bank_ids: [1, 2], scenario_ids: [5] }]);
  expect(screen.getByRole("columnheader", { name: "No shocks" })).toBeInTheDocument();
  expect(screen.getByText(/falls below its minimum in year 2/)).toHaveTextContent("multiplied by 0.70");
  expect(screen.getByText(/loses 400 million TND more/)).toHaveTextContent("40%");
  expect(screen.getByText("▼ −4.0 points")).toBeInTheDocument();
  expect(await screen.findByText(/changes the total capital ratio of North Bank/)).toHaveTextContent("▼ −6.0 points");
  expect(screen.getByText(/three parts of the business model/)).toHaveTextContent("▼ −6.0 points together");

  fireEvent.change(screen.getByLabelText("Indicator"), { target: { value: "npl_ratio" } });
  // A rise of bad loans is bad news.
  expect(screen.getAllByText("▲ +6.0 points", { selector: ".effect span" })[0]).toHaveClass("down");
  fireEvent.click(screen.getByRole("button", { name: /South Bank, Mild/ }));
  expect(screen.getByRole("heading", { name: "South Bank, “Mild”" })).toBeInTheDocument();
  expect(screen.getByText(/Even ten times stronger/)).toBeInTheDocument();
});

test("writes a scenario from past crises", async () => {
  const calls = serve({
    "POST /auth/refresh": stressUser,
    "GET /stress": [200, overview],
    "GET /stress/scenarios/generated?severity=100": [200, {
      severity: "100", cases: 14, npl_rise: 6.2, is_synthetic: false, shocks: { gdp: [7.5, 3.8, 0] },
    }],
    "POST /stress/scenarios": [201, overview.scenarios[1]],
  });
  open("/stress/scenarios");
  // Shared scenarios belong to the administrators.
  expect(await screen.findByRole("button", { name: "Change Mine" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Change Recession" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "New scenario" }));
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Deep crisis" } });
  fireEvent.change(screen.getByLabelText("Severity"), { target: { value: "100" } });
  fireEvent.click(screen.getByRole("button", { name: "Generate" }));
  await waitFor(() => expect(screen.getByLabelText("Recession, year 1")).toHaveValue(7.5));
  fireEvent.change(screen.getByLabelText("Fall in share prices, year 1"), { target: { value: "30" } });
  fireEvent.click(screen.getByRole("button", { name: "Save the scenario" }));
  await waitFor(() => expect(bodies(calls, "/stress/scenarios")).toEqual([{
    name: "Deep crisis", description: "", is_public: false, origin: "generated",
    shocks: { equity_market: [30, 0, 0], gdp: [7.5, 3.8, 0] },
  }]));
});

const insuranceUser: Answer = [200, { access_token: "token", user: { ...user, permissions: ["actuarial.use"] } }];
const pricingModel = {
  id: 1, name: "Drivers", created_at: "2026-12-22T10:00:00Z", is_synthetic: false,
  tariff: { base_frequency: 0.05, base_severity: 1800, frequency_factors: { driver_age: [2, 1] }, severity_factors: { driver_age: [1.1, 1] } },
  metrics: {
    contracts: 2000, expected_claims: 101, observed_claims: 98, expected_cost: 180000, observed_cost: 210000, explained: 0.04,
    groups: [{ expected: 0.04, observed: 0.03 }, { expected: 0.1, observed: 0.12 }],
  },
};
const product = {
  id: 2, name: "Motor", model_id: 1, months: 12, deductible: 200, coverage_limit: null, safety: 0.05, expenses: 0.2, profit: 0.05,
};
const insurance = {
  data: { description: "French contracts", contracts: 10000, claims: 500, is_synthetic: false },
  variables: [
    { name: "driver_age", label: "Age of the driver", classes: ["18 to 25", "26 or more"], is_choice: false },
    { name: "fuel", label: "Fuel", classes: ["Diesel", "Regular"], is_choice: true },
  ],
  models: [] as unknown[], products: [] as unknown[], quotes: [] as unknown[],
  triangles: [{ id: 1, name: "Published example", source: "Book", is_public: true }],
};

test("trains a pricing model, then saves a product and reads its margin", async () => {
  const state = structuredClone(insurance);
  const calls = serve({
    "POST /auth/refresh": insuranceUser,
    "GET /actuarial": () => [200, state],
    "POST /actuarial/models": () => { state.models = [pricingModel]; return [201, pricingModel]; },
    "POST /actuarial/products": () => { state.products = [product]; return [201, product]; },
    "GET /actuarial/products/2/margins?variable=driver_age": [200, [
      { label: "18 to 25", years: 100, premiums: 3000, flat_premiums: 1000, expected_claims: 2100, observed_claims: 2500 },
    ]],
  });
  open("/insurance");
  fireEvent.click(await screen.findByLabelText("Fuel"));
  fireEvent.click(screen.getByRole("button", { name: "Train the model" }));
  expect(await screen.findByText(/the model expects 101 claims/)).toHaveTextContent("98 happened");
  expect(bodies(calls, "/actuarial/models")).toEqual([{ name: "All variables", variables: ["driver_age"] }]);
  fireEvent.change(screen.getByLabelText(/^Deductible/), { target: { value: "200" } });
  fireEvent.click(screen.getByRole("button", { name: "Save the product" }));
  // One price for everyone loses money on young drivers.
  expect((await screen.findAllByText("−€1,500"))[0]).toHaveClass("down");
  expect(bodies(calls, "/actuarial/products")).toEqual([{
    name: "Motor liability", model_id: 1, months: 12, deductible: 200, coverage_limit: null, safety: 0.05, expenses: 0.2, profit: 0.05,
  }]);
});

test("explains a premium and simulates the insurer's results", async () => {
  const quote = {
    id: 7, product_id: 2, product: "Motor", created_at: "2026-12-22T10:00:00Z",
    profile: { driver_age: 20, bonus_malus: 100, vehicle_age: 3, vehicle_power: 6, fuel: "Regular", area: "D" },
    price: {
      yearly_frequency: 0.1, claim_probability: 0.095, payment_probability: 0.09, average_claim: 2000, average_payment: 1800,
      expected_claims: 180, safety: 9, expenses: 50.4, profit: 12.6, premium: 252,
    },
    average_cost: 100, factors: [{ name: "driver_age", label: "Age of the driver", factor: 2 }],
  };
  const state = structuredClone({ ...insurance, models: [pricingModel], products: [product] });
  const result = {
    contracts: 10000, charged: 252, years: 5000, premiums: 2520000, expenses: 504000, expected_claims: 1800000,
    average_claims: 1801000, worst_claims: 2400000, loss_probability: 0.12, capital: 384000, edges: [-400000, 0, 400000], counts: [600, 4400],
  };
  const calls = serve({
    "POST /auth/refresh": insuranceUser,
    "GET /actuarial": () => [200, state],
    "POST /actuarial/quotes": () => { state.quotes = [quote]; return [201, quote]; },
    "GET /actuarial/quotes/7/simulation?contracts=10000&premium=252": [200, result],
    "GET /actuarial/quotes/7/simulation?contracts=10000&premium=200": [200, { ...result, loss_probability: 0.61 }],
  });
  open("/insurance/quotes");
  fireEvent.change(await screen.findByLabelText(/Age of the driver/), { target: { value: "20" } });
  expect(screen.getByText("Not used by the model of this product")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Calculate the premium" }));
  expect(await screen.findByRole("heading", { name: "“Motor”: €252.00" })).toBeInTheDocument();
  expect(bodies(calls, "/actuarial/quotes")).toEqual([{ product_id: 2, profile: { driver_age: 20, fuel: "Diesel" } }]);
  expect(screen.getByText(/×2.00/)).toHaveClass("down");
  expect(await screen.findByText("12.0%")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Price charged (€)"), { target: { value: "200" } });
  fireEvent.click(screen.getByRole("button", { name: "Simulate" }));
  expect(await screen.findByText("61.0%")).toBeInTheDocument();
});

test("reads a claims triangle and accepts one pasted from Excel", async () => {
  const triangle = {
    ...insurance.triangles[0], first_year: 1, amounts: [[100, 150, 165], [200, 300], [100]],
    reserve: {
      factors: [1.5, 1.1], completed: [[100, 150, 165], [200, 300, 330], [100, 150, 165]],
      paid: [165, 300, 100], final: [165, 330, 165], reserves: [0, 30, 65], total: 95, error: 10,
    },
  };
  const calls = serve({
    "POST /auth/refresh": insuranceUser,
    "GET /actuarial": [200, insurance],
    "GET /actuarial/triangles/1": [200, triangle],
    "POST /actuarial/triangles": [201, triangle],
  });
  open("/insurance/reserves");
  expect(await screen.findByRole("heading", { name: "Published example: 95 to keep" })).toBeInTheDocument();
  expect(screen.getByText(/The usual error of this estimate is/)).toHaveTextContent("11% of it");
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Mine" } });
  const amounts = screen.getByLabelText(/^Total paid so far/);
  fireEvent.change(amounts, { target: { value: "10 abc" } });
  fireEvent.click(screen.getByRole("button", { name: "Calculate the reserve" }));
  expect(screen.getByRole("alert")).toHaveTextContent("Write only numbers");
  fireEvent.change(amounts, { target: { value: "100,5\t150\t160\n120\t180\n130\n" } });
  fireEvent.click(screen.getByRole("button", { name: "Calculate the reserve" }));
  await waitFor(() => expect(bodies(calls, "/actuarial/triangles")).toEqual([
    { name: "Mine", first_year: 2022, amounts: [[100.5, 150, 160], [120, 180], [130]] },
  ]));
});

const settings = { margin: 0.02, position_share: 0.1, max_invested: 0.9, stop_loss: 0.08 };
const agent = {
  id: 3, portfolio_id: 8, status: "running", settings, last_day: "2026-01-06",
  record: {
    buy: { count: 12, average_return: 0.004, right_share: 0.5 }, sell: null, everything: 0.002,
    ratings: 1, average_rating: 4,
  },
};
const agentState = {
  agent, model: trendModel,
  market: { as_of: "2026-01-05", regime: "falling", strategy: "rebound", volatility: 0.14, distance: -0.03 },
};
const decision = {
  id: 21, day: "2026-01-06", symbol: "AAPL", name: "Apple", action: "buy", regime: "falling", strategy: "rebound",
  probability: 0.6, usual: 0.56, order_status: "rejected", result: null, rating: null,
};
const withAgent: Server = {
  ...withPortfolio,
  "POST /auth/refresh": [200, { access_token: "token", user: { ...user, permissions: ["market.read", "agent.use"] } }],
  "GET /agent": [200, agentState],
  "GET /portfolios/8": [200, { ...portfolio, id: 8, name: "Trading agent", purpose: "agent" }],
  "GET /portfolios/8/performance": [200, []],
  "GET /agent/decisions?offset=0&limit=20&action=buy&action=sell": [200, { total: 1, items: [decision] }],
};

test("explains a decision of the agent, and rates it", async () => {
  let rating: number | null = null;
  const calls = serve({
    ...withAgent,
    "GET /agent/decisions/21": () => [200, {
      ...decision, rating, base_probability: 0.52, steps: forecast.steps,
      checks: [
        { name: "strong", passed: true, value: 0.04, level: 0.02 },
        { name: "oversold", passed: true, value: 31.2, level: 40 },
      ],
      order: {
        status: "rejected", quantity: 48.2, price: null, fees: null, risk_decision: "reject",
        risk_reasons: ["The portfolio would risk too much in one day."],
      },
    }],
    "PUT /agent/decisions/21/rating": () => {
      rating = 4;
      return [200, null];
    },
  });
  open("/agent");
  expect(await screen.findByText("calm and falling")).toBeInTheDocument();
  expect(await screen.findByText("Buy, refused")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Explain the decision on Apple, 6 Jan 2026" }));
  expect(await screen.findByText("The portfolio would risk too much in one day.")).toBeInTheDocument();
  expect(screen.getByRole("row", { name: /compared with the usual.*\+4\.0 points At least \+2\.0 points Met/ })).toBeInTheDocument();
  expect(screen.getByRole("row", { name: /RSI \(14 days\) 31 Under 40 Met/ })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "4" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "4" })).toHaveAttribute("aria-pressed", "true"));
  expect(bodies(calls, "/rating")).toEqual([{ rating: 4 }]);
});

test("stops the agent, and tries settings on past prices", async () => {
  let status = "running";
  const curve = (name: string, value: number) => ({ name, values: [100000, value], metrics: { ...metrics, final_value: value } });
  const calls = serve({
    ...withAgent,
    "GET /agent": () => [200, { ...agentState, agent: { ...agent, status } }],
    "POST /agent/stop": () => {
      status = "stopped";
      return [200, agentState];
    },
    "POST /agent/test": [200, {
      dates: ["2025-01-02", "2025-01-03"], initial_cash: 100000, costs: backtest.costs, risk_free_rate: 0.04,
      curves: [curve("agent", 99000), curve("equal_parts", 103000), curve("market", 102000)],
      regimes: { rising: 1, nervous: 1 }, assets: 18, model: trendModel,
    }],
  });
  open("/agent");
  fireEvent.click(await screen.findByRole("button", { name: "Stop the agent" }));
  expect(await screen.findByRole("button", { name: "Start the agent" })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText(/Size of a purchase/), { target: { value: "5" } });
  fireEvent.click(screen.getByRole("button", { name: "Test these settings on past prices" }));
  expect(await screen.findByText(/did worse than doing nothing/)).toBeInTheDocument();
  expect(screen.getByRole("row", { name: /The agent \$99,000\.00/ })).toBeInTheDocument();
  expect(bodies(calls, "/agent/test")).toEqual([{ ...settings, position_share: 0.05 }]);
  expect(bodies(calls, "/agent/settings")).toEqual([]);
});

test("asks for a proposal, then accepts it", async () => {
  const proposal = {
    id: 5, portfolio_id: 4, profile: "cautious", market_day: "2026-01-06", created_at: "", total_value: 100018,
    uses_model: true, status: "proposed", is_outdated: false, results: [],
    lines: [
      {
        asset_id: 2, symbol: "BOND2030", name: "US bond 2030", asset_class: "bond", current: 0, target: 0.2, trade: 20000,
        volatility: 0.03, probability: null, usual: null,
      },
      {
        asset_id: 1, symbol: "AAPL", name: "Apple", asset_class: "stock", current: 0.0102, target: 0, trade: -1020,
        volatility: 0.25, probability: 0.5, usual: 0.56,
      },
    ],
    measures: {
      before: { cash: 0.99, volatility: 0.002, value_at_risk: 0.0002, equivalent_holdings: 1 },
      after: { cash: 0.8, volatility: 0.006, value_at_risk: 0.0006, equivalent_holdings: 1 }, fees: 42,
    },
  };
  let saved: unknown[] = [];
  const calls = serve({
    ...withPortfolio,
    "GET /portfolios": [200, [{ id: 8, name: "Trading agent", purpose: "agent" }, { id: 4, name: "Main", purpose: "personal" }]],
    "GET /portfolios/4/recommendations": () => [200, saved],
    "POST /portfolios/4/recommendations": () => {
      saved = [proposal];
      return [201, proposal];
    },
    "POST /portfolios/4/recommendations/5/accept": () => {
      saved = [{
        ...proposal, status: "accepted",
        results: [{ symbol: "AAPL", side: "sell", status: "closed", quantity: 10, reasons: ["Not traded today."] }],
      }];
      return [200, saved[0]];
    },
  });
  // The portfolio of the agent is left out, even when it was the last one opened.
  localStorage.setItem("portfolio", "8");
  open("/recommendations");
  fireEvent.click(await screen.findByLabelText("Cautious"));
  fireEvent.click(screen.getByRole("button", { name: "Ask for a proposal" }));
  expect(await screen.findByText("Sell $1,020.00")).toBeInTheDocument();
  expect(bodies(calls, "/recommendations")).toEqual([{ profile: "cautious" }]);
  expect(screen.getByText("No prediction: chosen for its risk")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Accept and send the orders" }));
  expect(await screen.findByText("Not traded today.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Refuse" })).not.toBeInTheDocument();
});

const learner = { ...user, permissions: ["learning.use"] };
const signedLearner: Answer = [200, { ...signedIn, user: learner }];
const lessonCard = {
  id: 3, title: "Bonds", summary: "Loans that you can sell.", level: "beginner", topic: "bond",
  lessons: 1, lessons_done: 0, has_quiz: true, quiz_score: null, quiz_passed: false, has_exercise: true, exercise_passed: false,
};
const course = {
  ...lessonCard, pass_score: 0.75,
  lesson_list: [{
    id: 9, title: "Rates and prices", is_done: false, widget: "bond",
    content: "Prices **fall**.\n\n- see the [market](/market)\n- not [this](//evil.example)\n\n<b>plain</b>",
  }],
  questions: [{ id: 7, question: "Rates rise. What happens?", options: ["Prices rise", "Prices fall"] }],
  exercise: {
    id: 2, title: "Spread", instructions: "Buy two assets.", portfolio_id: null,
    rules: [{ name: "min_positions", level: 2 }, { name: "all_protected", level: null }],
  },
};

test("shows the progress and the next course", async () => {
  serve({
    "POST /auth/refresh": signedLearner,
    "GET /learning": [200, {
      progress: { lessons: 4, lessons_done: 3, quizzes: 2, quizzes_passed: 1, exercises: 1, exercises_passed: 0, next_course_id: 3 },
      courses: [lessonCard],
    }],
  });
  open("/learn/courses");
  expect(await screen.findByText("3 of 4")).toBeInTheDocument();
  expect(screen.getByText("Your next course")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Bonds" })).toHaveAttribute("href", "/learn/courses/3");
});

test("reads a lesson, answers the quiz and does the exercise", async () => {
  let current = course;
  const calls = serve({
    "POST /auth/refresh": signedLearner,
    "GET /learning/courses/3": () => [200, current],
    "POST /learning/lessons/9/finish": () => {
      current = { ...current, lesson_list: current.lesson_list.map((lesson) => ({ ...lesson, is_done: true })) };
      return [200, null];
    },
    "POST /learning/courses/3/quiz": [200, {
      score: 0, passed: false, results: [{ question_id: 7, chosen: 0, correct: 1, explanation: "New bonds pay more." }],
    }],
    "POST /learning/exercises/2/start": () => {
      current = { ...current, exercise: { ...current.exercise, portfolio_id: 12 as never } };
      return [201, { portfolio_id: 12 }];
    },
    "POST /learning/exercises/2/check": [200, {
      passed: false,
      results: [{ name: "min_positions", value: 1, level: 2, met: false }, { name: "all_protected", value: 1, level: 1, met: true }],
    }],
  });
  open("/learn/courses/3");
  expect(await screen.findByRole("link", { name: "market" })).toHaveAttribute("href", "/market");
  expect(screen.queryByRole("link", { name: "this" })).not.toBeInTheDocument();
  expect(screen.getByText("<b>plain</b>")).toBeInTheDocument();
  // 4% a year during 10 years, when new bonds pay 5%, then 4%.
  expect(screen.getByText("92.28")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText(/Rate of new bonds/), { target: { value: "4" } });
  expect(screen.getByText("100.00")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "I have finished this lesson" }));
  expect(await screen.findByText("Lesson finished")).toBeInTheDocument();

  fireEvent.click(screen.getByLabelText("Prices rise"));
  fireEvent.click(screen.getByRole("button", { name: "Check my answers" }));
  expect(await screen.findByText("New bonds pay more.")).toBeInTheDocument();
  expect(bodies(calls, "/quiz")).toEqual([{ answers: { 7: 0 } }]);
  expect(screen.getByText(/Your answer/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(screen.queryByText("New bonds pay more.")).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Start the exercise" }));
  fireEvent.click(await screen.findByRole("button", { name: "Check my work" }));
  expect(await screen.findByRole("row", { name: "Number of positions At least 2 1 Not met" })).toBeInTheDocument();
  expect(localStorage.getItem("portfolio")).toBe("12");
});

test("plays a week of a scenario, then sees the result", async () => {
  const run = {
    id: 5, scenario_id: 1, name: "Shock", description: "Calm markets.", kind: "simulated", total_weeks: 1, weeks: [], splits: [],
    values: [100000], cost_rate: 0.001, outcome: null, first_day: null, last_day: null,
  };
  const calls = serve({
    "POST /auth/refresh": signedLearner,
    "GET /scenarios/runs/5": [200, run],
    "PUT /scenarios/runs/5/weeks/1": () => {
      Object.assign(run, {
        weeks: [{ shares: -0.1, bonds: 0.02, gold: 0, headline: "A bank fails." }], splits: [{ shares: 0.2, bonds: 0.3, gold: 0.1 }],
        values: [100000, 98540],
        outcome: {
          result: -0.0146, shares_only: -0.101, equal_parts: -0.03, largest_fall: 0.0146, shares_largest_fall: 0.101, costs: 60, passed: true,
        },
      });
      return [200, run];
    },
  });
  open("/learn/scenarios/5");
  const shares = await screen.findByLabelText("Shares (S&P 500 fund) (%)");
  fireEvent.change(shares, { target: { value: "90" } });
  expect(screen.getByText(/You use 130% of your money/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Live week 1" })).toBeDisabled();
  fireEvent.change(shares, { target: { value: "20" } });
  expect(screen.getByText(/In cash: 40%/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Live week 1" }));
  expect(await screen.findByText("Succeeded")).toBeInTheDocument();
  expect(screen.getAllByText(/A bank fails/)).toHaveLength(2);
  expect(bodies(calls, "/weeks/1")).toEqual([{ shares: 0.2, bonds: 0.3, gold: 0.1 }]);
});

test("a real period played with invented prices is labelled as simulated", async () => {
  const scenario = {
    id: 2, name: "A real period", description: "", kind: "historical", total_weeks: 8, is_public: true, plays: 0, best_result: null,
  };
  serve({
    "POST /auth/refresh": signedLearner,
    "GET /scenarios": [200, [{ ...scenario, is_invented: true }, { ...scenario, id: 3, name: "Another period", is_invented: false }]],
  });
  open("/learn/scenarios");
  const card = await screen.findByRole("article", { name: "A real period" });
  expect(card).toHaveTextContent("Simulated, 8 weeks");
  expect(screen.getByRole("article", { name: "Another period" })).toHaveTextContent("Real prices, 8 weeks");
});

test("joins a challenge and shows equal ranks", async () => {
  const challenge = {
    id: 1, title: "First steps", description: "Best return wins.", starts_at: "2026-12-22T10:00:00Z", ends_at: "2027-01-05T10:00:00Z",
    status: "running", participants: 2, has_joined: false, portfolio_id: null as number | null,
    ranking: [{ rank: 1, username: "leila", total_return: 0.01, is_me: false }, { rank: 1, username: "omar", total_return: 0.01, is_me: false }],
  };
  serve({
    "POST /auth/refresh": signedLearner,
    "GET /challenges/1": () => [200, challenge],
    "POST /challenges/1/join": () => {
      Object.assign(challenge, {
        has_joined: true, portfolio_id: 21, ranking: [...challenge.ranking, { rank: 3, username: "sami", total_return: 0, is_me: true }],
      });
      return [201, challenge];
    },
  });
  open("/learn/challenges/1");
  fireEvent.click(await screen.findByRole("button", { name: "Join the challenge" }));
  expect(await screen.findByRole("row", { name: "3 sami You 0.00%" })).toBeInTheDocument();
  expect(screen.getByRole("row", { name: "1 omar 1.00%" })).toBeInTheDocument();
  expect(localStorage.getItem("portfolio")).toBe("21");
});

test("lets an administrator change a course", async () => {
  const stored = {
    id: 3, title: "Bonds", summary: "Loans.", level: "beginner", topic: "bond", is_published: true,
    lessons: [{ id: 9, title: "Rates", content: "Text.", widget: null }],
    questions: [{ id: 7, question: "What?", options: ["A", "B"], correct_option: 1, explanation: "Because." }],
    exercise: { title: "Spread", instructions: "Buy.", rules: [{ name: "max_position", level: 0.25 }] },
  };
  const calls = serve({
    "POST /auth/refresh": [200, { ...signedIn, user: { ...user, permissions: ["learning.manage"] } }],
    "GET /admin/learning/courses": [200, [stored]],
    "GET /admin/learning/courses/3": [200, stored],
    "PUT /admin/learning/courses/3": [200, stored],
  });
  open("/admin/learning");
  fireEvent.click(await screen.findByRole("button", { name: "Change Bonds" }));
  fireEvent.change(await screen.findByLabelText("Largest position (%)"), { target: { value: "30" } });
  fireEvent.click(screen.getByLabelText("Answer 1 of question 1 is right"));
  fireEvent.click(screen.getByRole("button", { name: "Add an answer" }));
  fireEvent.change(screen.getByLabelText("Answer 3 of question 1"), { target: { value: "C" } });
  fireEvent.click(screen.getByRole("button", { name: "Save the course" }));
  expect(await screen.findByRole("button", { name: "New course" })).toBeInTheDocument();
  expect(bodies(calls, "/admin/learning/courses/3")).toEqual([{
    ...stored,
    questions: [{ ...stored.questions[0], options: ["A", "B", "C"], correct_option: 0 }],
    exercise: { ...stored.exercise, rules: [{ name: "max_position", level: 0.3 }] },
  }]);
});

const supervisor: Answer = [200, { ...signedIn, user: { ...user, permissions: ["platform.supervise"] } }];

test("shows the activity and the state of the platform", async () => {
  serve({
    "POST /auth/refresh": supervisor,
    "GET /admin/supervision": [200, {
      users: { total: 12, locked: 1, new_this_week: 3, seen_this_week: 7 },
      activities: [{ name: "refused_orders", total: 9, this_week: 4 }],
      days: [{ day: "2026-12-21", orders: 0, simulations: 0 }, { day: "2026-12-22", orders: 6, simulations: 2 }],
      platform: {
        worker_is_running: false, market_date: "2026-02-03", database_bytes: 52428800, simulated_assets: 2, assets: 20, waiting_jobs: 0,
        failed_jobs_this_week: 1, models: [{ name: "Trend", version: 2, created_at: "2026-12-22T10:00:00Z", is_synthetic: false }],
        jobs: [{ id: 1, job_type: "ml.update", status: "failed", created_at: "2026-12-22T10:00:00Z", seconds: 2.5, error: "No price" }],
      },
    }],
  });
  open("/admin/overview");
  expect(await screen.findByRole("row", { name: "Orders refused by the risk check 4 9" })).toBeInTheDocument();
  expect(screen.getByRole("row", { name: /^22 Dec 2026 6 2$/ })).toBeInTheDocument();
  expect(screen.getByRole("row", { name: /Worker To check Stopped/ })).toBeInTheDocument();
  expect(screen.getByRole("row", { name: "Prices To check 18 of 20 assets have real prices" })).toBeInTheDocument();
  expect(screen.getByText("No price")).toBeInTheDocument();
});

test("deletes a saved simulation only after a confirmation", async () => {
  const line = { username: "sami", created_at: "2026-12-22T10:00:00Z", details: [{ label: "Momentum", value: "+3.0%" }] };
  let items = [
    { ...line, kind: "strategy", id: 4, title: "AAPL", summary: "Best: Momentum" },
    { ...line, kind: "recommendation", id: 4, title: "Cautious profile", summary: "Accepted" },
  ];
  const list = "GET /admin/supervision/results?";
  const calls = serve({
    "POST /auth/refresh": supervisor,
    [`${list}offset=0&limit=25`]: () => [200, { total: items.length, items }],
    [`${list}kind=strategy&offset=0&limit=25`]: () => [200, { total: 1, items: items.slice(0, 1) }],
    "DELETE /admin/supervision/results/strategy/4": () => {
      items = items.slice(1);
      return [200, null];
    },
  });
  open("/admin/overview/results");
  expect(await screen.findByText("1 to 2 of 2")).toBeInTheDocument();
  expect(screen.getAllByRole("button", { name: /^Delete/ })).toHaveLength(1);
  fireEvent.change(screen.getByLabelText("Type"), { target: { value: "strategy" } });
  expect(await screen.findByText("1 to 1 of 1")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Type"), { target: { value: "" } });
  await screen.findByText("1 to 2 of 2");
  fireEvent.click(screen.getByRole("button", { name: "Delete strategy test 4" }));
  expect(calls.mock.calls.some(([, init]) => init?.method === "DELETE")).toBe(false);
  fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Delete" }));
  expect(await screen.findByText("1 to 1 of 1")).toBeInTheDocument();
  expect(screen.queryByText("AAPL")).not.toBeInTheDocument();
});

test("a visitor creates an account, then answers the first questions", async () => {
  const newcomer = { ...investor, full_name: "Sami Trabelsi", is_onboarded: false };
  const calls = serve({
    ...withPortfolio,
    "POST /auth/refresh": signedOut,
    "GET /public/market": [200, market],
    "POST /auth/register": [201, { access_token: "token", user: newcomer }],
    "GET /onboarding": [200, { smallest: 1000, largest: 1000000, default: 100000 }],
    "POST /onboarding": [200, { ...investor, starting_capital: 50000 }],
    "GET /users/me/dashboard": [200, { panels: ["summary"] }],
  });
  open("/register");
  fireEvent.click(await screen.findByRole("button", { name: "Create account" }));
  expect(screen.getByText("Enter your full name.")).toBeInTheDocument();
  expect(screen.getByText("Accept the terms to create an account.")).toBeInTheDocument();
  const fill = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
  fill("Full name", "Sami Trabelsi");
  fill("Email", "sami@example.com");
  fill("Username", "sami");
  fill("Password", "blue river lamp 42");
  expect(screen.getByText("Password strength: Strong")).toBeInTheDocument();
  fill("Confirm the password", "another password");
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(screen.getByRole("button", { name: "Create account" }));
  expect(screen.getByText("The two passwords are different.")).toBeInTheDocument();
  expect(bodies(calls, "/register")).toEqual([]);
  fill("Confirm the password", "blue river lamp 42");
  fireEvent.click(screen.getByRole("button", { name: "Create account" }));

  // The first launch: the bell, the trader, the safe.
  fireEvent.click(await screen.findByRole("button", { name: "Fais sonner la cloche" }));
  expect(bodies(calls, "/register")).toEqual([{
    username: "sami", email: "sami@example.com", password: "blue river lamp 42", full_name: "Sami Trabelsi", accept_terms: true,
  }]);
  fireEvent.click(await screen.findByRole("radio", { name: "Hibou" }, { timeout: 3000 }));
  fireEvent.click(screen.getByRole("radio", { name: /Avancé/ }));
  fireEvent.click(screen.getByRole("button", { name: "Continuer" }));
  fireEvent.click(screen.getByRole("button", { name: "Ouvrir" }));
  expect(screen.getByText("Tu ne peux rien perdre de réel.")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "English" }));
  fireEvent.click(screen.getByRole("button", { name: "Change the amount" }));
  fill("Virtual money (USD)", "10");
  expect(screen.getByText("Choose between $1,000 and $1,000,000.")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Take it and continue" }));
  expect(bodies(calls, "/onboarding")).toEqual([]);
  fireEvent.click(screen.getByRole("button", { name: "$10,000" }));
  fireEvent.click(screen.getByRole("button", { name: "Take it and continue" }));
  expect(await screen.findByText("$100,018.00")).toBeInTheDocument();
  expect(bodies(calls, "/onboarding")).toEqual([{
    full_name: "Sami Trabelsi", experience_level: "advanced", interests: [], starting_capital: "10000", language: "en", trader: "owl",
  }]);
});

test("a forgotten password is replaced through the link of the email", async () => {
  const calls = serve({
    "POST /auth/refresh": signedOut,
    "GET /public/market": [200, market],
    "POST /auth/password/forgot": [202, null],
    "POST /auth/password/reset": [400, { error: { code: "invalid_link", message: "This link has expired." } }],
  });
  open("/forgot-password");
  fireEvent.click(await screen.findByRole("button", { name: "Send the link" }));
  expect(screen.getByText(/Enter a complete email address/)).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "sami@example.com" } });
  fireEvent.click(screen.getByRole("button", { name: "Send the link" }));
  expect(await screen.findByText(/a message is on its way/)).toBeInTheDocument();
  cleanup();

  open("/reset-password#secret");
  for (const label of ["New password", "Confirm the password"]) {
    fireEvent.change(await screen.findByLabelText(label), { target: { value: "a new long password" } });
  }
  fireEvent.click(screen.getByRole("button", { name: "Save the new password" }));
  expect(await screen.findByText("This link has expired.")).toBeInTheDocument();
  expect(bodies(calls, "/reset")).toEqual([{ token: "secret", new_password: "a new long password" }]);
});

test("the header finds an asset, shows the notifications and changes the theme", async () => {
  const event = {
    id: "order-1", kind: "trade", portfolio_id: 4, portfolio: "Main", symbol: "AAPL", side: "buy", order_type: "market",
    origin: "user", quantity: 10, price: 100.2, amount: 1002, realised_pnl: null, reasons: [],
    market_time: "2026-01-05T10:00:00", created_at: "2026-12-22T10:00:00Z", is_new: true,
  };
  const calls = serve({
    ...withPortfolio,
    "GET /watchlist": [200, ["AAPL"]],
    "DELETE /watchlist/AAPL": [200, []],
    "GET /activity?limit=8": [200, { unread: 1, events: [event] }],
    "POST /activity/seen": [200, null],
  });
  open("/watchlist");
  fireEvent.click(await screen.findByRole("button", { name: "Remove AAPL from the watchlist" }));
  expect(await screen.findByText("Your watchlist is empty")).toBeInTheDocument();

  fireEvent.click(await screen.findByRole("button", { name: "Notifications, 1 new" }));
  expect(await screen.findByText(/Bought 10 AAPL at/)).toBeInTheDocument();
  expect(await screen.findByRole("button", { name: "Notifications" })).toBeInTheDocument();
  expect(calls).toHaveBeenCalledWith("/api/v1/activity/seen", expect.objectContaining({ method: "POST" }));

  fireEvent.click(screen.getByRole("button", { name: "Use the light theme" }));
  expect(document.documentElement.dataset.theme).toBe("light");
  expect(localStorage.getItem("theme")).toBe("light");
  fireEvent.click(screen.getByRole("button", { name: "Use the dark theme" }));

  const search = screen.getByRole("combobox", { name: "Search assets and pages" });
  fireEvent.change(search, { target: { value: "economy" } });
  expect(screen.getByRole("option", { name: /Economy/ })).toBeInTheDocument();
  fireEvent.change(search, { target: { value: "nothing like this" } });
  expect(screen.getByText(/Nothing matches/)).toBeInTheDocument();
});

test("each kind of bank has its page, with its own banks", async () => {
  const islamic = { ...stressBanks[1], figures: { total_capital: 120, risk_weighted_assets: 1000, npl_ratio: 0.08 }, financing_mix: { sale: 0.65 }, estimated: ["total_capital"] };
  serve({ "POST /auth/refresh": stressUser, "GET /stress": [200, { ...overview, banks: [stressBanks[0], islamic] }] });
  open("/banking/islamic");
  expect(await screen.findByRole("region", { name: "South Bank" })).toHaveTextContent("12.0% *");
  expect(screen.getByText("Sale with a margin (murabaha)")).toBeInTheDocument();
  expect(screen.queryByRole("region", { name: "North Bank" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("link", { name: "Conventional banking" }));
  expect(await screen.findByRole("region", { name: "North Bank" })).toBeInTheDocument();
});

test("the sentiment and explanation pages show results, or say why there are none", async () => {
  serve({
    "POST /auth/refresh": asTrader,
    "GET /market": [200, market],
    "GET /models": [200, { models: [], last_training: null }],
    "GET /news/tones": [200, [{ symbol: "AAPL", name: "Apple", positive: 3, neutral: 1, negative: 0, score: 0.42 }]],
    "GET /news?limit=10&offset=0": [200, []],
    "GET /predictions/AAPL": [200, null],
    "GET /anomalies?days=365&symbol=AAPL": [500, { error: { code: "internal", message: "The server failed." } }],
  });
  open("/sentiment");
  expect(await screen.findByRole("row", { name: /Apple 3 1 0 0.42/ })).toBeInTheDocument();
  expect(await screen.findByText(/No articles yet/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("link", { name: "Explainable AI" }));
  expect(await screen.findByText(/Not available yet/)).toBeInTheDocument();
  expect(await screen.findByText("The server failed.")).toBeInTheDocument();
});

test("the audit log writes nested values in full", async () => {
  const entry = {
    id: 1, created_at: "2026-12-23T01:00:00Z", username: "sami", action: "agent.created", entity_type: "agent",
    entity_name: "sami", before_data: null, after_data: { settings: { margin: 0.02, classes: ["stock", "currency"] } },
  };
  serve({
    "POST /auth/refresh": [200, { access_token: "token", user: { ...user, permissions: ["audit.read"] } }],
    "GET /audit?limit=50": [200, [entry]],
  });
  open("/admin/audit");
  expect(await screen.findByText("settings: (margin: 0.02; classes: stock, currency)")).toBeInTheDocument();
});

const rewards = {
  points: 1000, goal: 1000, prize: 100, level: 1,
  levels: [{ number: 0, name: "Explorer", points: 0, is_reached: true }, { number: 1, name: "Practitioner", points: 150, is_reached: true }],
  streak: {
    current: 2, longest: 5, freezes: 1, is_done_today: true, next_bonus_days: 3, next_bonus_points: 50,
    week: [{ day: "2026-12-21", state: "missed" }, { day: "2026-12-22", state: "done" }, { day: "2026-12-23", state: "done" }],
  },
  recent: [], claim: null as null | { id: number; amount: number; status: string; created_at: string; decided_at: string | null },
};
const videoLesson = {
  id: 1, category: "crypto", level: "beginner", title: "What a blockchain records", summary: "A shared ledger.", minutes: 3,
  has_video: false, is_watched: false, is_passed: false, is_complete: false,
};
const demoCard = {
  holder: "sami", last_digits: "4017", expires: "12/29", tier: "Practitioner", level: 1, is_frozen: false, is_contactless: true,
  monthly_limit: 200, spent_this_month: 5, balance: 20, merchants: ["Bookshop"], entries: [],
};

test("the bell opens the visit once, then leads to the sign-in page", async () => {
  sessionStorage.clear();
  serve({ "POST /auth/refresh": signedOut, "GET /public/market": [200, market] });
  open("/");
  fireEvent.click(await screen.findByRole("button", { name: "Sound on" }));
  expect(localStorage.getItem("bell-muted")).toBe("yes");
  fireEvent.click(screen.getByRole("button", { name: "Ring the opening bell" }));
  expect(screen.getByText("The market is open")).toBeInTheDocument();
  expect(await screen.findByRole("button", { name: "Sign in" })).toBeInTheDocument();
  cleanup();
  open("/");
  expect(await screen.findByText("Learn to trade before it costs you anything")).toBeInTheDocument();
  sessionStorage.clear();
});

test("the bell plays its strikes, and says when the browser refuses", async () => {
  const strikes = vi.fn();
  const node = () => ({
    frequency: {}, detune: {}, start: strikes, stop: () => undefined, connect: (next: unknown) => next,
    gain: { setValueAtTime: () => undefined, exponentialRampToValueAtTime: () => undefined },
  });
  let state = "suspended";
  vi.stubGlobal("AudioContext", class {
    currentTime = 0;
    destination = {};
    get state() { return state; }
    resume = () => Promise.resolve();
    close = () => Promise.resolve();
    createOscillator = node;
    createGain = node;
    createDynamicsCompressor = node;
  });
  const { ringBell, silenceBell, STRIKES } = await import("./features/gate/sound");
  expect(await ringBell()).toBe("blocked");
  state = "running";
  expect(await ringBell()).toBe("played");
  expect(strikes).toHaveBeenCalledTimes(STRIKES.length * 9);
  silenceBell();
  localStorage.setItem("bell-muted", "yes");
  expect(await ringBell()).toBe("muted");
});

test("the Learn hub shows the streak and sends the claim", async () => {
  let current = rewards;
  const calls = serve({
    "POST /auth/refresh": signedLearner,
    "GET /academy/lessons": [200, [videoLesson]],
    "GET /rewards": () => [200, current],
    "GET /card": [200, demoCard],
    "POST /rewards/claims": () => {
      const claim = { id: 1, amount: 100, status: "pending", created_at: "2026-12-23T10:00:00Z", decided_at: null };
      current = { ...rewards, claim };
      return [201, claim];
    },
  });
  open("/learn");
  expect(await screen.findByText("Completed today")).toBeInTheDocument();
  expect(screen.getByText("Current level").closest("li")).toHaveTextContent("Practitioner");
  fireEvent.click(screen.getByRole("button", { name: "Claim to card" }));
  expect(await screen.findByText("Waiting for approval.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Claim to card" })).not.toBeInTheDocument();
  expect(calls.mock.calls.filter(([url]) => url.endsWith("/rewards/claims"))).toHaveLength(1);
});

test("a lesson without a video plays its text, then the quiz is marked", async () => {
  let lesson = {
    ...videoLesson, video_url: null, transcript: "First idea.\n\nSecond idea.", takeaways: ["Blocks are linked"], quiz_score: null,
    questions: [{ question: "What links blocks?", options: ["A hash", "A name"] }],
  };
  const calls = serve({
    "POST /auth/refresh": signedLearner,
    "GET /academy/lessons": [200, [videoLesson]],
    "GET /academy/lessons/1": () => [200, lesson],
    "GET /rewards": [200, rewards],
    "POST /academy/lessons/1/watched": () => {
      lesson = { ...lesson, is_watched: true };
      return [200, null];
    },
    "POST /academy/lessons/1/quiz": [200, { score: 1, passed: true, results: [{ chosen: 0, correct: 0, explanation: "The hash of the block before." }] }],
  });
  open("/learn/videos/1");
  fireEvent.click(await screen.findByRole("button", { name: "Play: What a blockchain records" }));
  fireEvent.click(screen.getByRole("button", { name: "Next slide" }));
  fireEvent.click(screen.getByRole("button", { name: "Finish" }));
  expect(await screen.findByText("Lesson watched")).toBeInTheDocument();
  fireEvent.click(screen.getByLabelText("A hash"));
  fireEvent.click(screen.getByRole("button", { name: "Check my answers" }));
  expect(await screen.findByText("The hash of the block before.")).toBeInTheDocument();
  expect(bodies(calls, "/quiz")).toEqual([{ answers: [0] }]);
});

test("videos only open in known players", async () => {
  const { embedAddress } = await import("./features/academy/Player");
  expect(embedAddress("https://www.youtube.com/watch?v=abc&t=3")).toBe("https://www.youtube-nocookie.com/embed/abc");
  expect(embedAddress("https://youtu.be/abc")).toBe("https://www.youtube-nocookie.com/embed/abc");
  expect(embedAddress("https://vimeo.com/123")).toBe("https://player.vimeo.com/video/123");
  expect(embedAddress("https://notyoutube.com/abc.mp4")).toBeNull();
});

test("the card is shown, frozen, and labelled as a demo", async () => {
  const calls = serve({
    "POST /auth/refresh": signedLearner,
    "GET /card": [200, demoCard],
    "POST /card/reveal": [200, { number: "5868992497224017", security_code: "682" }],
    "PATCH /card": [200, { ...demoCard, is_frozen: true }],
  });
  open("/card");
  expect(await screen.findByText("Demo / Promotional Reward Balance")).toBeInTheDocument();
  expect(screen.getByText("•••• •••• •••• 4017")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Show the details" }));
  expect(await screen.findByText("5868 9924 9722 4017")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Hide the details" }));
  await waitFor(() => expect(screen.queryByText("682")).not.toBeInTheDocument());
  fireEvent.click(screen.getByRole("switch", { name: "Freeze the card" }));
  expect(await screen.findByText("Frozen")).toBeInTheDocument();
  expect(bodies(calls, "/card")).toEqual([{ is_frozen: true }]);
});

test("the assistant sends the page with the question and shows the answer", async () => {
  const messages: unknown[] = [];
  const calls = serve({
    "POST /auth/refresh": [200, { ...signedIn, user: { ...user, permissions: ["learning.use", "market.read"] } }],
    "GET /market": [200, market],
    "GET /market/assets/AAPL": [200, { quote: apple, bond: null, accounts: [] }],
    "GET /assistant": () => [200, { mode: "rules", messages: [...messages] }],
    "POST /assistant/messages": () => {
      messages.push(
        { id: 1, role: "user", content: "Market or limit order?", source: null, created_at: "2026-12-23T10:00:00Z" },
        { id: 2, role: "assistant", content: "A **limit** order waits.", source: "rules", created_at: "2026-12-23T10:00:01Z" },
      );
      return [200, "A limit order waits."];
    },
  });
  open("/market/AAPL");
  fireEvent.click(await screen.findByRole("button", { name: "Trading assistant" }));
  expect(await screen.findByText("Prepared answers, no AI key is set")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Market or limit order?" }));
  expect(await screen.findByText("limit")).toBeInTheDocument();
  expect(bodies(calls, "/assistant/messages")).toEqual([{ text: "Market or limit order?", context: { symbol: "AAPL", lesson_id: null } }]);
});

test("virtual money goes into a personal portfolio", async () => {
  const calls = serve({
    ...withPortfolio,
    "GET /portfolios": [200, [{ id: 4, name: "Main", purpose: "personal" }, { id: 5, name: "Agent", purpose: "agent" }]],
    "GET /users/me/dashboard": [200, { panels: [] }],
    "POST /portfolios/4/deposits": [200, null],
  });
  open("/dashboard");
  fireEvent.click(await screen.findByRole("button", { name: "Deposit" }));
  fireEvent.click(await screen.findByRole("button", { name: "$10,000" }));
  expect(within(screen.getByRole("dialog")).queryByRole("option", { name: "Agent" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Add virtual money" }));
  expect(await screen.findByText("$10,000.00 of virtual money added to Main.")).toBeInTheDocument();
  expect(bodies(calls, "/deposits")).toEqual([{ amount: 10000 }]);
});

test("the order book shows both sides, and the last trades", async () => {
  serve({
    ...withPortfolio,
    "GET /watchlist": [200, []],
    "GET /market/assets/AAPL/book": [200, {
      bids: [{ price: 101.9, quantity: 10 }, { price: 101.8, quantity: 5 }], asks: [{ price: 102.1, quantity: 7 }], spread: 0.2,
      trades: [{ time: "2026-01-06T10:00:00", price: 102, quantity: 3, side: "buy" }],
    }],
  });
  open("/trade/AAPL");
  expect(await screen.findByRole("row", { name: "101.80 5 15" })).toBeInTheDocument();
  expect(screen.getByText("Spread 0.20")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Recent trades" }));
  expect(screen.getByRole("row", { name: "▲ 102.00 3 10:00" })).toBeInTheDocument();
});

test("an administrator approves a claim", async () => {
  const calls = serve({
    "POST /auth/refresh": [200, { ...signedIn, user: { ...user, permissions: ["learning.manage"] } }],
    "GET /admin/rewards/claims": [200, [{ id: 3, username: "leila", points: 1000, amount: 100, status: "pending", created_at: "2026-12-23T10:00:00Z", decided_at: null }]],
    "POST /admin/rewards/claims/3": [200, null],
  });
  open("/admin/learning/claims");
  fireEvent.click(await screen.findByRole("button", { name: "Approve leila" }));
  await waitFor(() => expect(bodies(calls, "/claims/3")).toEqual([{ decision: "pay" }]));
});

// The interactive guide.

const spy = { ...apple, symbol: "SPY", name: "S&P 500 fund", price: 500 };
const guideMarket = { ...market, quotes: [spy, apple] };
const newProgress: Progress = { status: "active", mission: "buy", step: null, language: "fr", trader: "fox", medals: [] };

/** A server that keeps the progress and carries out the orders, as the real one does. */
function serveGuide(first: Partial<Progress> | null, change: Server = {}, { cash = 100_000, held = 0 } = {}) {
  const account = { progress: first && { ...newProgress, ...first }, cash, held };
  const show = () => ({
    ...portfolio, cash: account.cash,
    open_positions: account.held > 0 ? [{ ...holding, symbol: "SPY", quantity: account.held, price: 500, value: 500 * account.held }] : [],
  });
  const calls = serve({
    ...withPortfolio,
    "GET /market": [200, guideMarket],
    "GET /portfolios/4": () => [200, show()],
    "GET /users/me/dashboard": [200, { panels: ["summary"] }],
    "GET /watchlist": [200, []],
    "GET /guide": () => [200, account.progress],
    "PUT /guide": () => {
      const [saved] = bodies(calls, "/guide").slice(-1) as Partial<Progress>[];
      account.progress = { ...newProgress, ...account.progress, ...saved };
      return [200, account.progress];
    },
    "POST /guide/medals/buy": () => {
      account.progress = { ...newProgress, mission: null, medals: ["buy"] };
      return [200, account.progress];
    },
    "POST /portfolios/4/orders/preview": [200, {
      waiting: false, price: 500, amount: 9500, accrued_interest: 0, fees: 9.5, cash_after: 90000, decision: "accept", reasons: [],
    }],
    "POST /portfolios/4/orders": () => {
      account.held = 19;
      return [201, { id: 1, symbol: "SPY", side: "buy", quantity: 19, status: "filled", reasons: [] }];
    },
    ...change,
  });
  return { account, calls };
}

const says = (words: RegExp) => waitFor(() => expect(document.querySelector("#guide-text")?.textContent).toMatch(words), { timeout: 3000 });
const press = (name: string) => fireEvent.click(document.querySelector(`[data-guide="${name}"]`) as Element);
const goOn = () => fireEvent.click(screen.getByRole("button", { name: "Continuer" }));
const type = (value: string) => fireEvent.change(screen.getByLabelText("Quantity"), { target: { value } });

afterEach(forgetSignals);

test("the guide leads a beginner to the first purchase, which they confirm themselves", { timeout: 20_000 }, async () => {
  const { account, calls } = serveGuide({ mission: null });
  open("/dashboard");
  fireEvent.click(await screen.findByRole("button", { name: "Jouer : Ton premier achat" }));
  await says(/argent virtuel/);
  goOn();
  await says(/Total value/);
  goOn();
  await says(/Available cash/);
  goOn();
  await says(/Touche Trading/);
  press("page:/trade");
  await says(/500 grandes entreprises/);
  goOn();
  await says(/monte et descend/);
  goOn();
  await says(/Touche Buy/);
  press("side-buy");
  await says(/Touche Market/);
  press("type-market");
  await says(/Touche 10%/);
  press("part-10");
  await says(/Touche Review: buy SPY/);
  press("review");
  await says(/Amount/);
  // The bubble is inside the window, which hides the rest of the page.
  expect(document.querySelector("dialog #guide-text")).not.toBeNull();
  goOn();
  await says(/Commission/);
  goOn();
  await says(/trop risqué/);
  goOn();
  await says(/À toi de décider/);
  expect(screen.queryByRole("button", { name: "Continuer" })).not.toBeInTheDocument();
  expect(bodies(calls, "/orders")).toEqual([]);
  press("order-confirm");
  await says(/Touche Portfolio/);
  expect(bodies(calls, "/orders")).toHaveLength(1);
  press("page:/portfolio");
  await says(/Voici ta position/);
  goOn();
  await says(/petit moins est normal/);
  goOn();
  expect(await screen.findByText("Médaille « Premier achat »")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Vendre ma position" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Explorer seul" })).toBeInTheDocument();
  // This role has no access to the lessons.
  expect(screen.queryByRole("button", { name: "Première leçon" })).not.toBeInTheDocument();
  await waitFor(() => expect(account.progress?.medals).toEqual(["buy"]));
});

test("the guide resumes at the same step, and goes back", async () => {
  const { account } = serveGuide({ step: "go-trade" });
  open("/dashboard");
  await says(/Touche Trading/);
  fireEvent.click(screen.getByRole("button", { name: "Retour" }));
  await says(/Available cash/);
  await waitFor(() => expect(account.progress?.step).toBe("cash"));
  // Another page is never forbidden: the guide waits.
  press("page:/market");
  await says(/changé de page/);
  fireEvent.click(screen.getByRole("button", { name: "Revenir" }));
  await says(/Available cash/);
  fireEvent.click(screen.getByRole("button", { name: "English" }));
  await says(/what you can still spend/);
  expect(document.querySelector(".guide-bubble")).toHaveAttribute("lang", "en");
});

test("a purchase already carried out is not proposed twice after a reload", async () => {
  serveGuide({ step: "confirm" }, {}, { held: 19 });
  open("/trade/SPY");
  await says(/Tu as déjà SPY/);
  fireEvent.click(screen.getByRole("button", { name: "Voir Portfolio" }));
  await says(/Touche Portfolio/);
});

test("the guide is put off, resumed, then left", async () => {
  const { account } = serveGuide({ step: "cash" });
  open("/dashboard");
  await says(/Available cash/);
  fireEvent.click(screen.getByRole("button", { name: "Plus tard" }));
  fireEvent.click(await screen.findByRole("button", { name: "Reprendre le guide" }));
  await says(/Available cash/);
  fireEvent.click(screen.getByRole("button", { name: "Quitter" }));
  await waitFor(() => expect(account.progress?.status).toBe("closed"));
  expect(screen.queryByRole("region", { name: "Guide" })).not.toBeInTheDocument();
  cleanup();

  open("/help");
  const again = await screen.findByRole("button", { name: "Refaire le guide" });
  await waitFor(() => expect(again).toBeEnabled());
  fireEvent.click(again);
  expect(await screen.findByRole("heading", { name: "Carte des missions" })).toBeInTheDocument();
});

test("a refused order brings the user back to the quantity", async () => {
  const { calls } = serveGuide({ step: "amount" }, {
    "POST /portfolios/4/orders/preview": [200, {
      waiting: false, price: 500, amount: 50000, accrued_interest: 0, fees: 50, cash_after: 50000, decision: "reject",
      reasons: ["SPY would be more than 25% of the portfolio."],
    }],
  });
  open("/trade/SPY");
  await says(/Touche 10%/);
  type("100");
  press("review");
  await says(/Achat refusé/);
  press("order-cancel");
  await says(/Touche 10%/);
  expect(bodies(calls, "/orders")).toEqual([]);
});

test("a lost connection never stops the guide, and never buys twice", { timeout: 10_000 }, async () => {
  let isDown = true;
  const { calls } = serveGuide({ step: "amount" }, {
    "POST /portfolios/4/orders": () => {
      if (isDown) throw new TypeError("Network down");
      return [201, { id: 1, symbol: "SPY", side: "buy", quantity: 19, status: "filled", reasons: [] }];
    },
  });
  open("/trade/SPY");
  await says(/Touche 10%/);
  press("part-10");
  await says(/Touche Review/);
  press("review");
  for (const words of [/Amount/, /Commission/, /trop risqué/]) {
    await says(words);
    goOn();
  }
  await says(/À toi de décider/);
  press("order-confirm");
  await says(/Connexion perdue/);
  isDown = false;
  press("order-confirm");
  await says(/Touche Portfolio/);
  const [first, second] = bodies(calls, "/orders") as { idempotency_key: string }[];
  expect(second?.idempotency_key).toBe(first?.idempotency_key);
});

test("an asset that is closed today, and a paused market, are explained", async () => {
  serveGuide({ step: "closed" }, { "GET /market": [200, { ...guideMarket, quotes: [{ ...spy, is_trading: false }, apple] }] });
  open("/trade/SPY");
  await says(/n’est pas échangé aujourd’hui/);
  goOn();
  await says(/Touche Buy/);
  cleanup();

  serveGuide({ step: "type" }, { "GET /market": [200, { ...guideMarket, clock: { ...market.clock, status: "paused" } }] });
  open("/trade/SPY");
  await says(/marché est en pause/);
});

test("a small capital buys a part of a share", async () => {
  serveGuide({ step: "amount" }, {}, { cash: 1000 });
  open("/trade/SPY");
  await says(/Touche 10%/);
  press("part-10");
  await says(/Écris 0.2 dans Quantity/);
  expect(screen.queryByRole("button", { name: "Continuer" })).not.toBeInTheDocument();
  type("0.2");
  fireEvent.click(await screen.findByRole("button", { name: "Continuer" }));
  await says(/Touche Review/);
  expect(smallQuantity({ cash: 5000, price: 507 })).toBe("0.9");
  expect(smallQuantity({ cash: 100, price: 500 })).toBe("0.02");
});

test("a missing element never holds the user", { timeout: 12_000 }, async () => {
  serveGuide({ step: "total" }, { "GET /users/me/dashboard": [200, { panels: ["news"] }] });
  open("/dashboard");
  await says(/La page arrive/);
  await waitFor(() => expect(screen.getByRole("button", { name: "Continuer" })).toBeInTheDocument(), { timeout: 7000 });
  goOn();
  await says(/La page arrive|Available cash/);
});

test("an account that never met the guide is not interrupted", async () => {
  serveGuide(null);
  open("/dashboard");
  expect(await screen.findByText("Total value")).toBeInTheDocument();
  expect(document.querySelector(".guide-bubble, .guide-screen, .guide-card")).toBeNull();
});

test("the texts of the guide stay short and lead to steps that exist", () => {
  const quote = { ...spy, is_trading: true };
  const world: World = {
    pathname: "/dashboard", market: { ...guideMarket, quotes: [quote] } as World["market"], tapped: true,
    ticket: { symbol: "SPY", price: 500, cash: 1000, held: 0, purpose: "personal" },
  };
  const texts = Object.values(WORDS).flatMap(({ fr, en }) => [fr, en]);
  for (const { steps, result } of MISSIONS) {
    texts.push(result.fr, result.en);
    const ids = steps.map(({ id }) => id);
    expect(new Set(ids).size).toBe(ids.length);
    for (const step of steps) {
      expect(step.id).toMatch(/^[a-z0-9-]{1,30}$/);
      const text = typeof step.text === "function" ? step.text(world) : step.text;
      texts.push(text.fr, text.en);
      const wanted = [...(step.needs ?? []).map(([, id]) => id), step.resume?.[1], step.other?.step];
      for (const id of wanted) if (id) expect(ids).toContain(id);
    }
  }
  const long = texts.flatMap((text) => text.split(/(?<=[.!?:]) /)).filter((sentence) => sentence.split(/\s+/).filter((word) => /[\p{L}\d]/u.test(word)).length > 15);
  expect(long).toEqual([]);
});

test("the bubble never covers the button, even above a keyboard", () => {
  const bubble = { width: 344, height: 150 };
  for (const height of [740, 400]) {
    for (let top = 60; top < height - 60; top += 20) {
      const target = { top, left: 20, width: 100, height: 44 };
      const at = place(target, { top: 0, left: 0, width: 360, height }, bubble);
      expect(at.top >= 0 && at.top + bubble.height <= height).toBe(true);
      const isApart = at.top >= top + 44 || at.top + bubble.height <= top;
      // In the middle of a short window there is no room: the page scrolls to make some.
      if (top + 44 + 172 <= height || top >= 172) expect(isApart).toBe(true);
    }
  }
});
