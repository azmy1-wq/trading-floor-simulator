import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import { AuthProvider } from "./features/auth/AuthContext";
import { api, setAccessToken } from "./lib/api";
import { routes } from "./routes";

type Answer = [status: number, body: unknown];
type Server = Record<string, Answer | (() => Answer)>;

const user = {
  id: 1, username: "sami", email: "sami@example.com", full_name: null,
  experience_level: "beginner", role: "user", permissions: ["parameters.read"],
};
const signedIn = { access_token: "token", user };
const signedOut: Answer = [401, { error: { code: "unauthorized", message: "Session ended" } }];
const ready = {
  status: "ok", database: "connected", schema_version: "0002", expected_schema_version: "0002",
};
const parameters = [
  { key: "trading.initial_cash", value: "100000.00", description: "Starting cash", updated_at: "" },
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

afterEach(() => {
  cleanup();
  setAccessToken(null);
  vi.unstubAllGlobals();
});

test("shows a healthy platform without signing in", async () => {
  serve({ "POST /auth/refresh": signedOut, "GET /health/ready": [200, ready] });
  open("/system");
  expect(await screen.findAllByText("Working")).toHaveLength(3);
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
    "PUT /parameters/trading.commission_rate": [200, { ...parameters[1], value: "0.0025" }],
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
