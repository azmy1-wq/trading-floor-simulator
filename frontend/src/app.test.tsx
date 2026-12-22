import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { AuthProvider } from "./features/auth/AuthContext";
import { api, setAccessToken } from "./lib/api";
import { routes } from "./routes";

// The test browser cannot draw. The mock keeps what the chart receives.
const drawn = vi.hoisted(() => ({ data: [] as unknown[] }));
vi.mock("lightweight-charts", () => {
  const series = { setData: (data: unknown[]) => { drawn.data = data; } };
  return {
    CandlestickSeries: "candles",
    LineSeries: "line",
    createChart: () => ({
      addSeries: () => series,
      subscribeCrosshairMove: () => undefined,
      timeScale: () => ({ fitContent: () => undefined }),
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
};
const signedIn = { access_token: "token", user };
const signedOut: Answer = [401, { error: { code: "unauthorized", message: "Session ended" } }];
const ready = {
  status: "ok", database: "connected", schema_version: "0003", expected_schema_version: "0003",
  worker: "running",
};
const parameters = [
  { key: "trading.initial_cash", value: "100000.00", description: "Starting cash", updated_at: "" },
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
  vi.unstubAllGlobals();
});

test("shows a healthy platform without signing in", async () => {
  serve({ "POST /auth/refresh": signedOut, "GET /health/ready": [200, ready] });
  open("/system");
  expect(await screen.findAllByText("Working")).toHaveLength(4);
});

test("reports an unreachable database while the API answers", async () => {
  serve({
    "POST /auth/refresh": signedOut,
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
  expect(screen.getByText("0.1%")).toBeInTheDocument();
  expect(screen.getByText("250")).toBeInTheDocument();
});

test("hides administration from a basic user", async () => {
  serve({ "POST /auth/refresh": [200, signedIn] });
  open("/admin/users");
  expect(await screen.findByText("Access refused")).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Users" })).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Parameters" })).toBeInTheDocument();
});

test("an administrator edits a rate in percent", async () => {
  const admin = { ...user, permissions: ["parameters.read", "parameters.manage"] };
  const calls = serve({
    "POST /auth/refresh": [200, { access_token: "token", user: admin }],
    "GET /parameters": [200, parameters],
    "PUT /parameters/trading.commission_rate": [200, { ...parameters[2], value: "0.0025" }],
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

test("opens on the market and follows live prices without reloading", async () => {
  const calls = serve({ "POST /auth/refresh": asTrader, "GET /market": [200, market] });
  open("/");
  expect(await screen.findByText("102.00")).toBeInTheDocument();
  expect(screen.getByText("▲ +2.00%")).toBeInTheDocument();
  expect(FakeSocket.last.url).not.toContain("token");
  FakeSocket.last.onopen?.();
  expect(FakeSocket.last.sent).toEqual(["token"]);

  const requests = calls.mock.calls.length;
  const lower = { ...apple, price: 99, change_percent: -1, source: "simulated" };
  act(() => FakeSocket.last.onmessage?.({ data: JSON.stringify({ ...market, quotes: [lower] }) }));
  expect(await screen.findByText("99.00")).toBeInTheDocument();
  expect(screen.getByText("▼ −1.00%")).toBeInTheDocument();
  expect(screen.getByText("Simulated")).toBeInTheDocument();
  expect(calls.mock.calls).toHaveLength(requests);
});

test("draws the stored prices and updates the current day", async () => {
  const day = (date: string, close: number) => ({ date, open: 100, high: 105, low: 95, close, volume: 1 });
  serve({
    "POST /auth/refresh": asTrader,
    "GET /market": [200, market],
    "GET /market/assets/AAPL": [200, { quote: apple, bond: null, accounts: [] }],
    "GET /market/assets/AAPL/bars?days=365": [200, [day("2026-01-05", 100), day("2026-01-06", 101)]],
    "GET /news?limit=20&offset=0&symbol=AAPL": [200, []],
  });
  open("/market/AAPL");
  const past = { time: "2026-01-05", open: 100, high: 105, low: 95, close: 100 };
  const now = { time: "2026-01-06", open: 101, high: 103, low: 100.5, close: 102 };
  await waitFor(() => expect(drawn.data).toEqual([past, now]));
  const next = { ...market, quotes: [{ ...apple, price: 104, day_high: 104 }] };
  act(() => FakeSocket.last.onmessage?.({ data: JSON.stringify(next) }));
  await waitFor(() => expect(drawn.data).toEqual([past, { ...now, high: 104, close: 104 }]));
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
