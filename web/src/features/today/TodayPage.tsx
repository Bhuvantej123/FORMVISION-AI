import { useMemo } from "react";
import { Link } from "react-router";

import { ApiFailure } from "@/api/client";
import { useAnalyses, useGeneratePlan, usePlan, useWorkouts } from "@/api/hooks";
import type { Plan, Session, StoredAnalysis, StoredWorkout } from "@/api/types";
import { Headline } from "@/design/Headline";
import { MotionField } from "@/design/MotionField";
import { motionForPattern } from "@/design/motions";
import { StickyHero } from "@/design/StickyHero";
import { Developing, ErrorPanel, FullScreenLoading } from "@/design/States";
import { CheckStrip } from "@/design/StatusMark";
import { WeekStrip, type StripDay } from "@/design/WeekStrip";
import { useMe } from "@/lib/activeProfile";
import { countText, DAY_NAMES, EXERCISE_NAMES, friendlyDate, isoDay, listSentence, mondayIndex, parseDay, sessionTitle, startOfWeek, VIEW_TEXT } from "@/lib/format";
import { useIsNarrow } from "@/lib/useMedia";

import { Suggestions } from "../progress/Suggestions";

function weekDays(plan: Plan, workouts: StoredWorkout[], now: Date): StripDay[] {
  const weekStart = startOfWeek(now).getTime();
  const loggedDays = new Set(
    workouts
      .map((workout) => parseDay(workout.performed_on))
      .filter((date) => date.getTime() >= weekStart && date.getTime() < weekStart + 7 * 86_400_000)
      .map(mondayIndex),
  );
  return DAY_NAMES.map((_, day) => {
    const session = plan.sessions.find((item) => item.day === day);
    return { planned: !!session, done: loggedDays.has(day), today: day === mondayIndex(now), title: session ? sessionTitle(session.kind) : undefined };
  });
}

function nextSession(plan: Plan, today: number): Session | undefined {
  for (let offset = 1; offset <= 7; offset++) {
    const found = plan.sessions.find((session) => session.day === (today + offset) % 7);
    if (found) return found;
  }
  return undefined;
}

const exerciseSentence = (session: Session) => {
  const names = session.items.map((item) => item.name);
  if (names.length <= 3) return `${listSentence(names)}.`;
  return `${names.slice(0, 3).join(", ")} and ${names.length - 3} more.`;
};

function LastCheck({ analyses, loading }: { analyses: StoredAnalysis[]; loading: boolean }) {
  const heading = (text: string, spacing = "mb-5") => (
    <h2 id="last-check" className={`title ${spacing}`}>
      {text}
    </h2>
  );
  if (loading) {
    return (
      <>
        {heading("Your last form check")}
        <Developing lines={2} />
      </>
    );
  }
  const last = analyses[0];
  if (!last) {
    return (
      <>
        {heading("You haven't checked your form yet", "mb-2")}
        <p className="muted measure mb-5">Film one set from the side. It takes about a minute.</p>
        <Link to="/check" viewTransition className="btn btn-primary">
          Check my form
        </Link>
      </>
    );
  }
  const name = EXERCISE_NAMES[last.exercise] ?? last.exercise;
  const statuses = Object.values(last.checks);
  const flagged = statuses.filter((status) => status === "possible_issue").length;
  const summary =
    last.status !== "ok"
      ? "This clip couldn't be assessed."
      : `${last.rep_count != null ? `${countText(last.rep_count, "rep")}, filmed ` : "Filmed "}${VIEW_TEXT[last.view] ?? ""}. ${flagged === 0 ? "No possible issues among the checks that angle allows." : `${countText(flagged, "possible issue")} to look at.`}`;
  return (
    <div>
      {heading("Your last form check")}
      <p className="title-s">{name}</p>
      <p className="faint mb-3">{friendlyDate(last.created_on)}</p>
      {statuses.length > 0 && <CheckStrip statuses={statuses as StoredCheck[]} className="mb-3" />}
      <p className="muted measure mb-4">{summary}</p>
      <Link to={`/history/checks/${last.id}`} viewTransition className="link subtitle tap">
        See this check
      </Link>
    </div>
  );
}

type StoredCheck = "good" | "borderline" | "possible_issue" | "could_not_assess";

export function Component() {
  const me = useMe();
  const plan = usePlan(me.id);
  const workouts = useWorkouts(me.id);
  const analyses = useAnalyses(me.id);
  const rebuild = useGeneratePlan();
  const narrow = useIsNarrow();

  const now = useMemo(() => new Date(), []);
  const today = mondayIndex(now);
  const logged = workouts.data?.pages.flatMap((page) => page.data) ?? [];
  const checks = analyses.data?.pages.flatMap((page) => page.data) ?? [];

  if (plan.isPending) return <FullScreenLoading />;

  if (plan.error) {
    const noPlan = plan.error instanceof ApiFailure && plan.error.code === "plan_not_found";
    return (
      <div className="gutter flex min-h-dvh flex-col justify-center gap-5 pb-28">
        {noPlan ? (
          <>
            <Headline size="l" lines={[`${me.name}, let's`, "build your week."]} />
            {rebuild.error && <ErrorPanel error={rebuild.error} />}
            <div className="flex flex-wrap gap-3">
              <button type="button" className="btn btn-primary" disabled={rebuild.isPending} onClick={() => rebuild.mutate(me.id)}>
                Build my plan
              </button>
              <Link to="/me" viewTransition className="btn btn-quiet">
                Check my details
              </Link>
            </div>
          </>
        ) : (
          <ErrorPanel error={plan.error} onRetry={() => plan.refetch()} />
        )}
      </div>
    );
  }

  const current = plan.data.plan;
  const session = current.sessions.find((item) => item.day === today);
  const next = nextSession(current, today);
  const doneToday = logged.some((workout) => workout.performed_on === isoDay(now));
  const days = weekDays(current, logged, now);
  const plannedCount = current.sessions.length;
  const loggedThisWeek = days.filter((day) => day.done).length;

  const lead = session ?? next;
  const firstCheck = lead?.items.find((item) => item.form_check)?.form_check;

  const frieze = motionForPattern(lead?.items.find((item) => ["squat", "push", "lunge", "core"].includes(item.pattern))?.pattern);

  let lines: string[];
  if (session && doneToday) lines = ["Done for today.", next ? `Next up is ${next.day_name}.` : "Enjoy the rest."];
  else if (session) lines = [`${DAY_NAMES[today]}.`, `${sessionTitle(session.kind)},`, `about ${Math.round(session.estimated_minutes)} minutes.`];
  else lines = ["Rest day.", next ? `Next up is ${next.day_name}.` : "Nothing planned yet."];

  return (
    <>
      <StickyHero>
        <div className="lamp" style={narrow ? ({ "--lamp-x": "62%", "--lamp-y": "30%", "--lamp-w": "90%", "--lamp-h": "46%" } as React.CSSProperties) : undefined} />
        {!narrow && <MotionField motion={frieze} interactive anchor={[0.82, 0.74]} heightShare={0.56} spacing={0.05} echoes={12} className="[mask-image:linear-gradient(to_right,transparent_30%,black_66%)]" />}
        <div className="gutter relative z-10 flex min-h-dvh flex-col justify-end pb-[calc(var(--dock-space)+0.5rem)] pt-24 short:pt-20">
          {/* On a phone the figure gets its own space, standing on a floor above the headline. */}
          {narrow && (
            <div className="relative mx-[calc(var(--gutter)*-1)] -mt-14 mb-5 min-h-[10rem] flex-1">
              <MotionField motion={frieze} interactive anchor={[0.76, 0.9]} heightShare={0.78} spacing={0.085} echoes={7} />
            </div>
          )}
          <Headline lines={lines} className={lines.length > 2 ? "short:text-[12.5dvh]" : undefined} />
          {session && !doneToday && <p className="rise measure muted mt-4 text-[1.08rem] [--delay:380ms] sm:mt-5 short:mt-3">{exerciseSentence(session)}</p>}

          <div className="short:mt-5 short:flex short:items-end short:gap-10">
            <div className="rise mt-6 flex flex-wrap gap-3 [--delay:500ms] max-sm:gap-2 short:mt-0">
              {session && !doneToday ? (
                <Link to={`/plan?day=${today}`} viewTransition className="btn btn-primary max-sm:px-3.5">
                  Start this session
                </Link>
              ) : (
                <Link to="/plan" viewTransition className="btn btn-primary max-sm:px-3.5">
                  See my week
                </Link>
              )}
              <Link to={firstCheck ? `/check?exercise=${firstCheck}` : "/check"} viewTransition className="btn btn-quiet bg-ground/40 backdrop-blur-sm max-sm:px-3.5">
                Check my form
              </Link>
            </div>

            <div className="rise mt-7 max-w-[34rem] [--delay:620ms] sm:mt-9 short:mt-0 short:w-[24rem]">
              <WeekStrip days={days} />
            </div>
          </div>
        </div>
      </StickyHero>

      <div className="sheet gutter pb-[calc(var(--dock-space)+2rem)] pt-12 sm:pt-16">
        {!plan.data.up_to_date && (
          <div className="mb-12 flex flex-col gap-3 rounded-2xl border-[1.5px] border-line-strong p-5 sm:flex-row sm:items-center sm:justify-between">
            <p className="measure">You changed your details since this plan was built. Rebuild it to apply them.</p>
            <button type="button" className="btn btn-primary btn-small shrink-0" disabled={rebuild.isPending} onClick={() => rebuild.mutate(me.id)}>
              Rebuild my plan
            </button>
          </div>
        )}

        <div className="grid gap-14 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)] lg:gap-20">
          <section aria-labelledby="next-steps">
            <h2 id="next-steps" className="title mb-5">
              Next steps
            </h2>
            <Suggestions
              profileId={me.id}
              limit={3}
              stacked
              emptyText="Log a session or two and suggestions will appear here."
              emptyAction={
                lead && (
                  <Link to={`/plan/log/${lead.day}`} viewTransition className="btn btn-quiet mt-5">
                    Log a workout
                  </Link>
                )
              }
            />
          </section>

          <div className="flex flex-col gap-14">
            <section aria-labelledby="last-check">
              <LastCheck analyses={checks} loading={analyses.isPending} />
            </section>

            <section aria-labelledby="this-week">
              <h2 id="this-week" className="title mb-3">
                This week
              </h2>
              <p className="muted mb-3">
                {loggedThisWeek} of {countText(plannedCount, "planned session")} logged.
              </p>
              <Link to="/history" viewTransition className="link subtitle tap">
                See my history
              </Link>
            </section>
          </div>
        </div>
      </div>
    </>
  );
}
