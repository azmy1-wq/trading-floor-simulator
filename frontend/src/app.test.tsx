import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import { routes } from "./routes";

function open(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
    </QueryClientProvider>,
  );
}

function answer(status: number, body: unknown) {
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(body), { status })));
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("shows a healthy platform", async () => {
  answer(200, {
    status: "ok", database: "connected", schema_version: "0001", expected_schema_version: "0001",
  });
  open("/");
  expect(await screen.findAllByText("Working")).toHaveLength(3);
});

test("reports an unreachable database while the API answers", async () => {
  answer(503, {
    status: "unavailable", database: "unreachable", schema_version: null,
    expected_schema_version: "0001",
  });
  open("/system");
  expect(await screen.findByText("Cannot be reached")).toBeInTheDocument();
  expect(screen.getAllByText("Working")).toHaveLength(1);
});

test("reports an unreachable server", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("failed"); }));
  open("/system");
  expect(await screen.findByText("The server cannot be reached.")).toBeInTheDocument();
});

test("shows parameters in readable units", async () => {
  const updated_at = "2026-12-22T00:00:00Z";
  answer(200, [
    { key: "trading.initial_cash", value: "100000.00", description: "Starting cash", updated_at },
    { key: "trading.commission_rate", value: "0.0010", description: "Commission", updated_at },
  ]);
  open("/parameters");
  expect(await screen.findByText("$100,000.00")).toBeInTheDocument();
  expect(screen.getByText("0.1%")).toBeInTheDocument();
});

test("shows a message for an unknown address", async () => {
  open("/nothing");
  expect(await screen.findByText("Page not found")).toBeInTheDocument();
});
