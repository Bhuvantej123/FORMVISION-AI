import clsx from "clsx";
import { Moon, Sun } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { Link, Navigate, NavLink, Outlet, useLocation, useMatch } from "react-router";

import { ApiFailure } from "@/api/client";
import { useProfile } from "@/api/hooks";
import { ErrorPanel, FullScreenLoading } from "@/design/States";
import { Wordmark } from "@/design/MotionGlyph";
import { MeProvider, useActiveProfile } from "@/lib/activeProfile";
import { currentTheme, flipTheme, type Theme } from "@/lib/theme";

const DESTINATIONS = [
  { to: "/", label: "Today", end: true },
  { to: "/plan", label: "Plan", end: false },
  { to: "/check", label: "Check", end: false },
  { to: "/library", label: "Library", end: false },
  { to: "/progress", label: "Progress", end: false },
];

export function ThemeToggle({ className }: { className?: string }) {
  const [theme, setTheme] = useState<Theme>(currentTheme);
  const next = theme === "dark" ? "light" : "dark";
  return (
    <button
      type="button"
      aria-label={`Switch to ${next} mode`}
      className={clsx("grid size-11 place-items-center rounded-full border-[1.5px] border-line transition-colors duration-150 hover:border-line-strong", className)}
      onClick={(event) => {
        const box = event.currentTarget.getBoundingClientRect();
        setTheme(flipTheme(box.left + box.width / 2, box.top + box.height / 2));
      }}
    >
      {theme === "dark" ? <Sun size={19} aria-hidden="true" /> : <Moon size={19} aria-hidden="true" />}
    </button>
  );
}

function Dock() {
  const location = useLocation();
  const isActive = (to: string, end: boolean) => {
    if (to === "/progress") return location.pathname.startsWith("/progress") || location.pathname.startsWith("/history");
    return end ? location.pathname === to : location.pathname.startsWith(to);
  };
  return (
    <nav aria-label="Main" className="pointer-events-none fixed inset-x-0 bottom-0 z-40 flex justify-center px-3 pb-[max(0.9rem,env(safe-area-inset-bottom))]">
      {/* The transition name stays on the list: on a parent it would stop the blur from seeing the page. */}
      <ul data-dock className="pointer-events-auto flex w-full max-w-[34rem] items-center gap-0.5 rounded-full border border-line bg-ground-deep/90 p-1.5 shadow-[0_18px_50px_-12px_rgb(var(--shadow)/0.8)] backdrop-blur-xl [view-transition-name:dock]">
        {DESTINATIONS.map(({ to, label, end }) => {
          const active = isActive(to, end);
          return (
            <li key={to} className="min-w-0 flex-1 basis-0">
              <NavLink
                to={to}
                end={end}
                viewTransition
                aria-current={active ? "page" : undefined}
                className={clsx(
                  "relative flex min-h-11 items-center justify-center rounded-full px-1 text-center font-display text-[0.88rem] font-[620] transition-colors duration-200 [font-stretch:92%] max-[360px]:text-[0.76rem] max-[360px]:[font-stretch:80%]",
                  active ? "text-ground" : "text-ink-2 hover:text-ink",
                )}
              >
                {active && <motion.span layoutId="dock-pill" className="absolute inset-0 rounded-full bg-ink" transition={{ duration: 0.42, ease: [0.16, 1, 0.3, 1] }} />}
                <span className="relative">{label}</span>
              </NavLink>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

function Header({ name }: { name: string }) {
  return (
    <header className="gutter absolute inset-x-0 top-0 z-30 flex items-center justify-between py-4">
      <Link to="/" viewTransition aria-label="FORMVISION, go to today" className="rounded-md py-2">
        <Wordmark />
      </Link>
      <div className="flex items-center gap-2">
        <Link to="/me" viewTransition className="chip min-w-11 max-w-44 justify-center" aria-label={`Your profile: ${name}`}>
          <span className="sm:hidden">{name.charAt(0).toUpperCase()}</span>
          <span className="hidden truncate sm:inline">{name}</span>
        </Link>
        <ThemeToggle />
      </div>
    </header>
  );
}

/** Everything behind a profile: finds the person, or sends them to set one up. */
export function RequireProfile() {
  const { id, setId } = useActiveProfile();
  const query = useProfile(id);
  const immersive = useMatch("/check/jobs/:jobId/result");
  const missing = query.error instanceof ApiFailure && query.error.status === 404;

  // A remembered profile can be gone, for example after a fresh database.
  useEffect(() => {
    if (missing) setId(null);
  }, [missing, setId]);

  if (id == null || missing) return <Navigate to="/welcome" replace />;
  if (query.isPending) return <FullScreenLoading />;
  if (query.error) {
    return (
      <div className="gutter flex min-h-dvh items-center">
        <ErrorPanel error={query.error} onRetry={() => query.refetch()} />
      </div>
    );
  }
  return (
    <MeProvider value={query.data}>
      {!immersive && <Header name={query.data.name} />}
      <main id="main" className="flex min-h-dvh flex-col">
        <Outlet />
      </main>
      {!immersive && <Dock />}
    </MeProvider>
  );
}
