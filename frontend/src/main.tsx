// First, so that the styles of single features can replace them.
import "@fontsource-variable/ibm-plex-sans";
import "@fontsource/ibm-plex-mono/500.css";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/charts.css";
import "./styles/layout.css";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { AuthProvider } from "./features/auth/AuthContext";
import { ApiError } from "./lib/api";
import { startInstall } from "./lib/install";
import { routes } from "./routes";

/** Asking again helps when the server is away, not when it has refused. */
const retry = (failures: number, error: Error) =>
  failures < 3 && !(error instanceof ApiError && error.status >= 400 && error.status < 500);

const queryClient = new QueryClient({
  // Several parts of a page read the same data: one request is enough.
  defaultOptions: { queries: { staleTime: 5_000, retry } },
});
startInstall();
const router = createBrowserRouter(routes);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
    </QueryClientProvider>
  </StrictMode>,
);
