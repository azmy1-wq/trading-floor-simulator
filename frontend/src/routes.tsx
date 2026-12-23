import { Link, Navigate, type RouteObject } from "react-router";
import { RolesPage } from "./features/admin-roles/RolesPage";
import { UsersPage } from "./features/admin-users/UsersPage";
import { OverviewPage } from "./features/admin-overview/OverviewPage";
import { PerformancePage } from "./features/admin-overview/PerformancePage";
import { ResultsPage } from "./features/admin-overview/ResultsPage";
import { ClaimsPage } from "./features/admin-learning/ClaimsPage";
import { CoursesPage } from "./features/admin-learning/CoursesPage";
import { ManageChallengesPage } from "./features/admin-learning/ManageChallengesPage";
import { MarketScenariosPage } from "./features/admin-learning/MarketScenariosPage";
import { VideoLessonsPage } from "./features/admin-learning/VideoLessonsPage";
import { HubPage } from "./features/academy/HubPage";
import { LessonPage } from "./features/academy/LessonPage";
import { TopicPage } from "./features/academy/TopicPage";
import { AgentPage } from "./features/agent/AgentPage";
import { ExplainPage } from "./features/ai/ExplainPage";
import { ModelsPage } from "./features/ai/ModelsPage";
import { PredictionsPage } from "./features/ai/PredictionsPage";
import { SentimentPage } from "./features/ai/SentimentPage";
import { AnalysisPage } from "./features/analysis/AssetAnalysis";
import { AuditPage } from "./features/audit/AuditPage";
import { useAuth } from "./features/auth/AuthContext";
import { ForgotPasswordPage, ResetPasswordPage } from "./features/auth/PasswordPages";
import { RegisterPage } from "./features/auth/RegisterPage";
import { RequireAccess } from "./features/auth/RequireAccess";
import { SignInPage } from "./features/auth/SignInPage";
import { BankingPage } from "./features/banking/BankingPage";
import { CardPage } from "./features/card/CardPage";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { StrategiesPage } from "./features/backtests/StrategiesPage";
import { GatePage } from "./features/gate/GatePage";
import { HelpPage } from "./features/help/HelpPage";
import { ProductsPage } from "./features/insurance/ProductsPage";
import { QuotesPage } from "./features/insurance/QuotesPage";
import { ReservesPage } from "./features/insurance/ReservesPage";
import { ChallengePage, ChallengesPage } from "./features/learning/ChallengesPage";
import { CoursePage } from "./features/learning/CoursePage";
import { LearnPage } from "./features/learning/LearnPage";
import { RunPage, ScenariosPage as MarketGamesPage } from "./features/learning/ScenariosPage";
import { LandingPage } from "./features/landing/LandingPage";
import { TermsPage } from "./features/landing/TermsPage";
import { AssetPage } from "./features/market/AssetPage";
import { DataPage } from "./features/market/DataPage";
import { EconomyPage } from "./features/market/EconomyPage";
import { ExplorePage } from "./features/market/ExplorePage";
import { MarketPage } from "./features/market/MarketPage";
import { NewsPage } from "./features/news/NewsPage";
import { OnboardingPage } from "./features/onboarding/OnboardingPage";
import { ParametersPage } from "./features/parameters/ParametersPage";
import { HistoryPage, PortfolioPage } from "./features/portfolio/PortfolioPage";
import { ProfilePage } from "./features/profile/ProfilePage";
import { RecommendationsPage } from "./features/recommendations/RecommendationsPage";
import { RiskPage } from "./features/risk/Risk";
import { ScenariosPage } from "./features/stress/ScenariosPage";
import { StressPage } from "./features/stress/StressPage";
import { SystemPage } from "./features/system/SystemPage";
import { TradingPage } from "./features/trading/TradingPage";
import { WatchlistPage } from "./features/watchlist/WatchlistPage";
import { AppShell } from "./layout/AppShell";
import { PublicShell } from "./layout/PublicShell";
import { allowed, sections } from "./navigation";

/** The first page of the sidebar that the role allows. */
function StartPage() {
  const { can } = useAuth();
  const [first] = allowed(sections, can);
  return <Navigate to={first?.pages[0]?.path ?? "/profile"} replace />;
}

function NotFound() {
  return (
    <section className="wrap text-page">
      <h1>Page not found</h1>
      <p>The address is wrong, or the page has moved.</p>
      <Link className="button secondary" to="/">Back to the start page</Link>
    </section>
  );
}

/** The menus appear once the user is known. Visitors are sent to the sign-in page first. */
function PrivateShell() {
  const { user } = useAuth();
  return user?.is_onboarded ? <AppShell /> : <RequireAccess />;
}

export const routes: RouteObject[] = [
  { path: "gate", element: <GatePage /> },
  { path: "sign-in", element: <SignInPage /> },
  { path: "register", element: <RegisterPage /> },
  { path: "forgot-password", element: <ForgotPasswordPage /> },
  { path: "reset-password", element: <ResetPasswordPage /> },
  { path: "onboarding", element: <OnboardingPage /> },
  {
    element: <PublicShell />,
    children: [
      { index: true, element: <LandingPage /> },
      { path: "explore", element: <ExplorePage /> },
      { path: "explore/:symbol", element: <ExplorePage /> },
      { path: "terms", element: <TermsPage /> },
      { path: "*", element: <NotFound /> },
    ],
  },
  {
    element: <PrivateShell />,
    children: [
      { path: "start", element: <StartPage /> },
      { path: "profile", element: <ProfilePage /> },
      { path: "help", element: <HelpPage /> },
      // Addresses of the first interface.
      { path: "system", element: <Navigate to="/admin/system" replace /> },
      {
        element: <RequireAccess permission="trading.use" />,
        children: [
          { path: "dashboard", element: <DashboardPage /> },
          { path: "trade", element: <TradingPage /> },
          { path: "trade/:symbol", element: <TradingPage /> },
          { path: "portfolio", element: <PortfolioPage /> },
          { path: "portfolio/history", element: <HistoryPage /> },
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
          { path: "card", element: <CardPage /> },
          { path: "learn", element: <HubPage /> },
          { path: "learn/topics/:topic", element: <TopicPage /> },
          { path: "learn/videos/:id", element: <LessonPage /> },
          { path: "learn/courses", element: <LearnPage /> },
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
          { path: "admin/system", element: <SystemPage /> },
        ],
      },
      {
        element: <RequireAccess permission="learning.manage" />,
        children: [
          { path: "admin/learning", element: <CoursesPage /> },
          { path: "admin/learning/scenarios", element: <MarketScenariosPage /> },
          { path: "admin/learning/challenges", element: <ManageChallengesPage /> },
          { path: "admin/learning/videos", element: <VideoLessonsPage /> },
          { path: "admin/learning/claims", element: <ClaimsPage /> },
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
          { path: "banking/conventional", element: <BankingPage category="conventional" /> },
          { path: "banking/islamic", element: <BankingPage category="non_conventional" /> },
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
          { path: "watchlist", element: <WatchlistPage /> },
          { path: "analysis", element: <AnalysisPage /> },
          { path: "analysis/:symbol", element: <AnalysisPage /> },
          { path: "predictions", element: <PredictionsPage /> },
          { path: "sentiment", element: <SentimentPage /> },
          { path: "explain", element: <ExplainPage /> },
          { path: "explain/:symbol", element: <ExplainPage /> },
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
        element: <RequireAccess permission="parameters.manage" />,
        children: [{ path: "admin/settings", element: <ParametersPage /> }],
      },
      {
        element: <RequireAccess permission="models.manage" />,
        children: [{ path: "admin/models", element: <ModelsPage /> }],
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
    ],
  },
];
