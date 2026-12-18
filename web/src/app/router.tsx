import { createBrowserRouter, Link, useRouteError } from "react-router";

import { Headline } from "@/design/Headline";
import { ErrorPanel } from "@/design/States";

import { RequireProfile } from "./Shell";

function CrashScreen() {
  const error = useRouteError();
  return (
    <div className="gutter flex min-h-dvh flex-col justify-center gap-6">
      <Headline size="l" lines={["This screen stopped working."]} />
      <ErrorPanel error={error} />
      <div>
        <a href="/" className="btn btn-primary">
          Go to today
        </a>
      </div>
    </div>
  );
}

function NotFound() {
  return (
    <div className="gutter flex min-h-dvh flex-col justify-center gap-6">
      <Headline size="l" lines={["There's nothing here."]} />
      <p className="muted measure">The link may be old, or the page may have moved.</p>
      <div>
        <Link to="/" viewTransition className="btn btn-primary">
          Go to today
        </Link>
      </div>
    </div>
  );
}

export const router = createBrowserRouter([
  {
    errorElement: <CrashScreen />,
    children: [
      { path: "/welcome", lazy: () => import("@/features/onboarding/WelcomePage") },
      { path: "/welcome/setup", lazy: () => import("@/features/onboarding/SetupPage") },
      {
        element: <RequireProfile />,
        children: [
          { path: "/", lazy: () => import("@/features/today/TodayPage") },
          { path: "/plan", lazy: () => import("@/features/plan/PlanPage") },
          { path: "/plan/log/:day", lazy: () => import("@/features/plan/LogPage") },
          { path: "/library", lazy: () => import("@/features/library/LibraryPage") },
          { path: "/library/:exerciseId", lazy: () => import("@/features/library/ExercisePage") },
          { path: "/check", lazy: () => import("@/features/check/CheckPage") },
          { path: "/check/live", lazy: () => import("@/features/check/LivePage") },
          { path: "/check/jobs/:jobId", lazy: () => import("@/features/check/JobPage") },
          { path: "/check/jobs/:jobId/result", lazy: () => import("@/features/results/ResultsPage") },
          { path: "/history", lazy: () => import("@/features/history/HistoryPage") },
          { path: "/history/checks/:analysisId", lazy: () => import("@/features/results/SavedResultPage") },
          { path: "/progress", lazy: () => import("@/features/progress/ProgressPage") },
          { path: "/me", lazy: () => import("@/features/me/MePage") },
          { path: "*", element: <NotFound /> },
        ],
      },
    ],
  },
]);
