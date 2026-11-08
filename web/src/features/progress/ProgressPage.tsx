import { Link } from "react-router";

import { useProgress } from "@/api/hooks";
import type { ProgressSummary } from "@/api/types";
import { Headline } from "@/design/Headline";
import { Developing, ErrorPanel } from "@/design/States";
import { useMe } from "@/lib/activeProfile";
import { countText, EXERCISE_NAMES, parseDay, VIEW_TEXT } from "@/lib/format";

import { CheckColumns, CheckLegend, ChartTable, TrendLine, WeekColumns, type TrendPoint, type WeekDatum } from "./charts";
import { ProgressTabs } from "./ProgressTabs";
import { Suggestions } from "./Suggestions";

const shortDay = (iso: string) => parseDay(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short" });

function ExerciseTrends({ summary }: { summary: ProgressSummary }) {
  const exercises = [...summary.exercises].sort((a, b) => b.sessions - a.sessions);
  return (
    <div className="grid gap-x-12 gap-y-12 sm:grid-cols-2 xl:grid-cols-3">
      {exercises.map((exercise) => {
        const unit = exercise.unit === "reps" ? "reps" : "seconds";
        const data: TrendPoint[] = exercise.points.map((point) => ({
          label: shortDay(point.day),
          value: point.best_set,
          flagged: point.pain,
          note: point.pain ? "Pain reported" : undefined,
        }));
        return (
          <article key={exercise.exercise_id} aria-label={exercise.name}>
            <h3 className="subtitle">
              <Link to={`/library/${exercise.exercise_id}`} viewTransition className="link tap decoration-transparent hover:decoration-current">
                {exercise.name}
              </Link>
            </h3>
            <p className="muted mb-2 text-[0.92rem]">
              Best set, in {unit}. {exercise.sessions === 1 ? "Log it again to see a trend." : `${exercise.sessions} sessions.`}
            </p>
            <TrendLine data={data} unit={unit} />
            {data.some((point) => point.flagged) && <p className="faint mt-1 text-[0.86rem]">A diamond marks a session where you reported pain.</p>}
            <ChartTable caption={`${exercise.name} best set by date`} columns={["Date", "Best set", "Total", "Felt", "Pain"]} rows={exercise.points.map((point) => [shortDay(point.day), point.best_set, point.total, point.effort, point.pain ? "Yes" : "No"])} />
          </article>
        );
      })}
    </div>
  );
}

function FormTrends({ summary }: { summary: ProgressSummary }) {
  return (
    <div className="flex flex-col gap-14">
      {summary.form.map((group) => {
        const name = EXERCISE_NAMES[group.exercise] ?? group.exercise;
        const roms = group.points.filter((point) => point.mean_rom_deg != null);
        const holds = group.points.filter((point) => point.hold_seconds != null);
        const reps = group.points.filter((point) => point.rep_count != null);
        return (
          <article key={`${group.exercise}-${group.view}-${group.media_type}`} aria-label={`${name}, ${VIEW_TEXT[group.view]}`}>
            <h3 className="title-s">{name}</h3>
            <p className="muted mb-5">
              {group.media_type === "photo" ? "Photos" : "Videos"} {VIEW_TEXT[group.view] ?? ""}. {countText(group.points.length, "check")}.
            </p>
            <div className="grid gap-x-12 gap-y-8 lg:grid-cols-2">
              <div>
                <p className="subtitle mb-2">Results of each check</p>
                <CheckLegend />
                <CheckColumns
                  data={group.points.map((point) => ({
                    label: shortDay(point.day),
                    good: point.checks_good,
                    borderline: point.checks_borderline,
                    flagged: point.checks_flagged,
                  }))}
                />
                <ChartTable
                  caption={`${name} check results by date`}
                  columns={["Date", "Possible issues", "Borderline", "Good", "Checks that ran", "Reps"]}
                  rows={group.points.map((point) => [shortDay(point.day), point.checks_flagged, point.checks_borderline, point.checks_good, point.checks_assessed, point.rep_count ?? "n/a"])}
                />
              </div>
              {roms.length > 0 && (
                <div>
                  <p className="subtitle">Average range of motion</p>
                  <p className="muted mb-2 text-[0.92rem]">{roms.length === 1 ? "Check again to see a trend." : "In degrees."}</p>
                  <TrendLine data={roms.map((point) => ({ label: shortDay(point.day), value: Math.round(point.mean_rom_deg!) }))} unit="degrees" />
                </div>
              )}
              {holds.length > 0 && (
                <div>
                  <p className="subtitle">Hold time</p>
                  <p className="muted mb-2 text-[0.92rem]">{holds.length === 1 ? "Check again to see a trend." : "In seconds."}</p>
                  <TrendLine data={holds.map((point) => ({ label: shortDay(point.day), value: Math.round(point.hold_seconds! * 10) / 10 }))} unit="seconds" />
                </div>
              )}
              {roms.length === 0 && holds.length === 0 && reps.length > 0 && (
                <div>
                  <p className="subtitle">Reps counted</p>
                  <p className="muted mb-2 text-[0.92rem]">Range of motion needs a side view, so it isn't measured here.</p>
                  <TrendLine data={reps.map((point) => ({ label: shortDay(point.day), value: point.rep_count! }))} unit="reps" />
                </div>
              )}
            </div>
          </article>
        );
      })}
      <p className="muted measure">Checks from different camera angles measure different things, so they're kept apart and never compared.</p>
    </div>
  );
}

export function Component() {
  const me = useMe();
  const progress = useProgress(me.id);

  if (progress.isPending) {
    return (
      <div className="gutter pb-32 pt-24">
        <ProgressTabs />
        <Developing lines={4} className="max-w-xl" />
      </div>
    );
  }
  if (progress.error) {
    return (
      <div className="gutter pb-32 pt-24">
        <ProgressTabs />
        <ErrorPanel error={progress.error} onRetry={() => progress.refetch()} />
      </div>
    );
  }

  const summary = progress.data;

  if (!summary.has_data) {
    return (
      <div className="gutter pb-[calc(var(--dock-space)+2rem)] pt-24">
        <ProgressTabs />
        <Headline size="l" lines={["Nothing", "logged yet."]} className="mb-6" />
        <p className="muted measure mb-6 text-[1.08rem]">Everything here comes from what you log and the form checks you run, so it starts empty and never makes anything up.</p>
        <div className="flex flex-wrap gap-3">
          <Link to="/plan" viewTransition className="btn btn-primary">
            See my week
          </Link>
          <Link to="/check" viewTransition className="btn btn-quiet">
            Check my form
          </Link>
        </div>
      </div>
    );
  }

  const weeks: WeekDatum[] = summary.weeks.map((week, index) => ({ label: shortDay(week.week_start), count: week.workouts, current: index === summary.weeks.length - 1 }));
  const totalChecks = summary.form.reduce((sum, group) => sum + group.points.length, 0);

  return (
    <>
      <div className="relative overflow-hidden">
        <div className="lamp [--lamp-x:85%] [--lamp-y:10%] [--lamp-w:55%] [--lamp-h:100%]" />
        <div className="gutter relative pb-10 pt-24">
        <ProgressTabs />
        <Headline size="l" lines={[`${countText(summary.total_workouts, "workout")} logged.`, `${summary.workouts_last_7_days} in the last 7 days.`]} />
        </div>
      </div>

      <div className="sheet gutter flex flex-col gap-16 pb-[calc(var(--dock-space)+2rem)] pt-12 sm:pt-16">
        <div className="grid gap-14 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)] lg:gap-20">
          <section aria-labelledby="weekly" className="min-w-0">
            <h2 id="weekly" className="title mb-1">
              Workouts each week
            </h2>
            <p className="muted mb-4">The last {summary.weeks.length} weeks.</p>
            <WeekColumns data={weeks} planned={summary.planned_days_per_week ?? null} />
            <ChartTable caption="Workouts per week" columns={["Week starting", "Workouts"]} rows={summary.weeks.map((week) => [shortDay(week.week_start), week.workouts])} />
          </section>

          <section aria-labelledby="suggestions" className="min-w-0">
            <h2 id="suggestions" className="title mb-5">
              Suggestions
            </h2>
            <Suggestions profileId={me.id} limit={2} stacked emptyText="Log a session or two and suggestions will appear here." />
          </section>
        </div>

        {summary.exercises.length > 0 && (
          <section aria-labelledby="best-sets">
            <h2 id="best-sets" className="title mb-6">
              Your best sets
            </h2>
            <ExerciseTrends summary={summary} />
          </section>
        )}

        <section aria-labelledby="form-checks">
          <h2 id="form-checks" className="title mb-6">
            Your form checks
          </h2>
          {totalChecks > 0 ? (
            <FormTrends summary={summary} />
          ) : (
            <div className="measure">
              <p className="muted mb-4">You haven't run a form check that could be assessed yet.</p>
              <Link to="/check" viewTransition className="btn btn-primary">
                Check my form
              </Link>
            </div>
          )}
          {summary.analyses_not_assessed > 0 && (
            <p className="faint measure mt-6 text-[0.92rem]">
              {countText(summary.analyses_not_assessed, "upload")} couldn't be assessed, so {summary.analyses_not_assessed === 1 ? "it isn't" : "they aren't"} counted here.
            </p>
          )}
        </section>
      </div>
    </>
  );
}
