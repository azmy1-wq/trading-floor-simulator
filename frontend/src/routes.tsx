import { Link, Navigate, type RouteObject } from "react-router";
import { RolesPage } from "./features/admin-roles/RolesPage";
import { UsersPage } from "./features/admin-users/UsersPage";
import { OverviewPage } from "./features/admin-overview/OverviewPage";
import { PerformancePage } from "./features/admin-overview/PerformancePage";
import { ResultsPage } from "./features/admin-overview/ResultsPage";
import { CoursesPage } from "./features/admin-learning/CoursesPage";
import { ManageChallengesPage } from "./features/admin-learning/ManageChallengesPage";
import { MarketScenariosPage } from "./features/admin-learning/MarketScenariosPage";
import { AgentPage } from "./features/agent/AgentPage";
import { ModelsPage } from "./features/ai/ModelsPage";
import { PredictionsPage } from "./features/ai/PredictionsPage";
import { AuditPage } from "./features/audit/AuditPage";
import { useAuth } from "./features/auth/AuthContext";
import { RegisterPage } from "./features/auth/RegisterPage";
import { RequireAccess } from "./features/auth/RequireAccess";
import { SignInPage } from "./features/auth/SignInPage";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { StrategiesPage } from "./features/backtests/StrategiesPage";
import { ProductsPage } from "./features/insurance/ProductsPage";
import { QuotesPage } from "./features/insurance/QuotesPage";
import { ReservesPage } from "./features/insurance/ReservesPage";
import { ChallengePage, ChallengesPage } from "./features/learning/ChallengesPage";
import { CoursePage } from "./features/learning/CoursePage";
import { LearnPage } from "./features/learning/LearnPage";
import { RunPage, ScenariosPage as MarketGamesPage } from "./features/learning/ScenariosPage";
import { AssetPage } from "./features/market/AssetPage";
import { DataPage } from "./features/market/DataPage";
import { EconomyPage } from "./features/market/EconomyPage";
import { MarketPage } from "./features/market/MarketPage";
import { NewsPage } from "./features/news/NewsPage";
import { ParametersPage } from "./features/parameters/ParametersPage";
import { PortfolioPage } from "./features/portfolio/PortfolioPage";
import { ProfilePage } from "./features/profile/ProfilePage";
import { RecommendationsPage } from "./features/recommendations/RecommendationsPage";
import { RiskPage } from "./features/risk/Risk";
import { ScenariosPage } from "./features/stress/ScenariosPage";
import { StressPage } from "./features/stress/StressPage";
import { SystemPage } from "./features/system/SystemPage";
import { AppShell } from "./layout/AppShell";

function StartPage() {
  const { can } = useAuth();
  const start = can("trading.use") ? "/dashboard" : can("market.read") ? "/market" : "/profile";
  return <Navigate to={start} replace />;
}

function NotFound() {
  return (
    <section>
      <h1>Page not found</h1>
      <Link to="/">Back to the start page</Link>
    </section>
  );
}

export const routes: RouteObject[] = [
  {
    element: <AppShell />,
    children: [
      { path: "sign-in", element: <SignInPage /> },
      { path: "register", element: <RegisterPage /> },
      { path: "system", element: <SystemPage /> },
      {
        element: <RequireAccess />,
        children: [
          { index: true, element: <StartPage /> },
          { path: "profile", element: <ProfilePage /> },
        ],
      },
      {
        element: <RequireAccess permission="trading.use" />,
        children: [
          { path: "dashboard", element: <DashboardPage /> },
          { path: "portfolio", element: <PortfolioPage /> },
          { path: "risk", element: <RiskPage /> },
          { path: "recommendations", element: <RecommendationsPage /> },
        ],
      },
      {
        element: <RequireAccess permission="agent.use" />,
        children: [{ path: "agent", element: <AgentPage /> }],
      },
      {
        element: <RequireAccess permission="learning.use" />,
        children: [
          { path: "learn", element: <LearnPage /> },
          { path: "learn/courses/:id", element: <CoursePage /> },
          { path: "learn/scenarios", element: <MarketGamesPage /> },
          { path: "learn/scenarios/:id", element: <RunPage /> },
          { path: "learn/challenges", element: <ChallengesPage /> },
          { path: "learn/challenges/:id", element: <ChallengePage /> },
        ],
      },
      {
        element: <RequireAccess permission="platform.supervise" />,
        children: [
          { path: "admin/overview", element: <OverviewPage /> },
          { path: "admin/overview/users", element: <PerformancePage /> },
          { path: "admin/overview/results", element: <ResultsPage /> },
        ],
      },
      {
        element: <RequireAccess permission="learning.manage" />,
        children: [
          { path: "admin/learning", element: <CoursesPage /> },
          { path: "admin/learning/scenarios", element: <MarketScenariosPage /> },
          { path: "admin/learning/challenges", element: <ManageChallengesPage /> },
        ],
      },
      {
        element: <RequireAccess permission="backtests.use" />,
        children: [
          { path: "strategies", element: <StrategiesPage /> },
          { path: "strategies/:id", element: <StrategiesPage /> },
        ],
      },
      {
        element: <RequireAccess permission="stress.use" />,
        children: [
          { path: "stress", element: <StressPage /> },
          { path: "stress/scenarios", element: <ScenariosPage /> },
          { path: "stress/:id", element: <StressPage /> },
        ],
      },
      {
        element: <RequireAccess permission="actuarial.use" />,
        children: [
          { path: "insurance", element: <ProductsPage /> },
          { path: "insurance/quotes", element: <QuotesPage /> },
          { path: "insurance/reserves", element: <ReservesPage /> },
        ],
      },
      {
        element: <RequireAccess permission="market.read" />,
        children: [
          { path: "market", element: <MarketPage /> },
          { path: "market/:symbol", element: <AssetPage /> },
          { path: "predictions", element: <PredictionsPage /> },
          { path: "models", element: <ModelsPage /> },
          { path: "economy", element: <EconomyPage /> },
          { path: "news", element: <NewsPage /> },
        ],
      },
      {
        element: <RequireAccess permission="data.manage" />,
        children: [{ path: "admin/data", element: <DataPage /> }],
      },
      {
        element: <RequireAccess permission="parameters.read" />,
        children: [{ path: "parameters", element: <ParametersPage /> }],
      },
      {
        element: <RequireAccess permission="users.manage" />,
        children: [{ path: "admin/users", element: <UsersPage /> }],
      },
      {
        element: <RequireAccess permission="roles.manage" />,
        children: [{ path: "admin/roles", element: <RolesPage /> }],
      },
      {
        element: <RequireAccess permission="audit.read" />,
        children: [{ path: "admin/audit", element: <AuditPage /> }],
      },
      { path: "*", element: <NotFound /> },
    ],
  },
];
