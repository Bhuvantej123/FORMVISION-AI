import { useMemo, useState } from "react";
import { Link } from "react-router";

import { ApiFailure } from "@/api/client";
import { useAnalyses, useDeleteWorkout, useExercises, useWorkouts } from "@/api/hooks";
import type { CheckStatus, StoredAnalysis, StoredWorkout } from "@/api/types";
import { Headline } from "@/design/Headline";
import { Developing, ErrorPanel } from "@/design/States";
import { CheckStrip, StatusShape } from "@/design/StatusMark";
import { useMe } from "@/lib/activeProfile";
import { countText, EXERCISE_NAMES, friendlyDate, monthHeading, VIEW_TEXT } from "@/lib/format";
import { useToast } from "@/lib/toast";

import { ProgressTabs } from "../progress/ProgressTabs";

type Entry = { kind: "workout"; date: string; id: number; workout: StoredWorkout } | { kind: "check"; date: string; id: number; check: StoredAnalysis };

const EFFORT_TEXT: Record<string, string> = { easy: "felt easy", ok: "felt about right", hard: "felt hard" };

function amountsText(amounts: number[], unit: string) {
  if (unit === "seconds" && amounts.length === 1 && amounts[0] >= 120) return `${Math.round((amounts[0] / 60) * 2) / 2} minutes`;
  return `${amounts.join(", ")} ${unit === "reps" ? "reps" : "seconds"}`;
}

/** One bar for each set in order, as tall as that set came to its target. The exact numbers are in the row. */
function SetStrip({ workout }: { workout: StoredWorkout }) {
  const sets = workout.entries.flatMap((entry) => entry.amounts.map((amount) => (entry.target_high > 0 ? Math.min(1, amount / entry.target_high) : 1)));
  return (
    <span aria-hidden="true" className="hidden h-7 shrink-0 items-end gap-[2px] sm:flex">
      {sets.slice(0, 30).map((share, index) => (
        <span key={index} className="w-[5px] rounded-t-[2px] bg-ink" style={{ height: `${Math.max(14, share * 100)}%` }} />
      ))}
    </span>
  );
}

function WorkoutRow({ workout, names }: { workout: StoredWorkout; names: Map<string, string> }) {
  const me = useMe();
  const remove = useDeleteWorkout(me.id);
  const toast = useToast();
  const [confirming, setConfirming] = useState(false);
  const pain = workout.entries.some((entry) => entry.pain);
  const setCount = workout.entries.reduce((sum, entry) => sum + entry.amounts.length, 0);
  const first = names.get(workout.entries[0]?.exercise_id ?? "");
  const others = workout.entries.length - 1;
  const title = first ? `Workout: ${first}${others > 0 ? ` and ${others} more` : ""}` : `Workout, ${countText(workout.entries.length, "exercise")}`;
  return (
    <li className="border-b border-line">
      <details className="group">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-4 py-4 [&::-webkit-details-marker]:hidden">
          <span className="min-w-0">
            <span className="subtitle block">{title}</span>
            <span className="muted text-[0.94rem]">
              {friendlyDate(workout.performed_on)}. {countText(setCount, "set")}.
              {pain && (
                <span className="ml-2 inline-flex items-center gap-1.5 text-ink">
                  <StatusShape status="possible_issue" size={12} />
                  Pain reported
                </span>
              )}
            </span>
          </span>
          <span className="flex shrink-0 items-center gap-5">
            <SetStrip workout={workout} />
            <svg viewBox="0 0 16 16" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="faint shrink-0 transition-transform duration-200 group-open:rotate-45">
              <path d="M8 2v12M2 8h12" />
            </svg>
          </span>
        </summary>
        <div className="pb-5">
          <ul className="flex flex-col gap-2">
            {workout.entries.map((entry) => (
              <li key={entry.exercise_id}>
                <span className="subtitle">{names.get(entry.exercise_id) ?? entry.exercise_id}: </span>
                <span className="num">{amountsText(entry.amounts, entry.unit)}</span>
                <span className="muted">
                  , {EFFORT_TEXT[entry.effort]}
                  {entry.pain && ", with pain"}
                </span>
              </li>
            ))}
          </ul>
          {workout.notes && <p className="muted measure mt-3">{workout.notes}</p>}
          <div className="mt-4 flex flex-wrap items-center gap-2">
            {confirming ? (
              <>
                <span>Delete this workout?</span>
                <button
                  type="button"
                  className="btn btn-danger btn-small"
                  disabled={remove.isPending}
                  onClick={() =>
                    remove.mutate(workout.id, {
                      onSuccess: () => toast("Workout deleted"),
                      onError: (error) => toast(error instanceof ApiFailure ? error.message : "The workout couldn't be deleted."),
                    })
                  }
                >
                  Delete workout
                </button>
                <button type="button" className="btn btn-quiet btn-small" onClick={() => setConfirming(false)}>
                  Keep it
                </button>
              </>
            ) : (
              <button type="button" className="btn btn-quiet btn-small" onClick={() => setConfirming(true)}>
                Delete workout
              </button>
            )}
          </div>
        </div>
      </details>
    </li>
  );
}

function CheckRow({ check }: { check: StoredAnalysis }) {
  const name = EXERCISE_NAMES[check.exercise] ?? check.exercise;
  const statuses = Object.values(check.checks) as CheckStatus[];
  const assessed = check.status === "ok";
  return (
    <li className="border-b border-line">
      <Link to={`/history/checks/${check.id}`} viewTransition className="flex items-center justify-between gap-4 py-4">
        <span className="min-w-0">
          <span className="subtitle block">Form check, {name.toLowerCase()}</span>
          <span className="muted text-[0.94rem]">
            {friendlyDate(check.created_on)}.{" "}
            {assessed ? `${check.rep_count != null ? `${countText(check.rep_count, "rep")}, ` : ""}${check.media_type === "photo" ? "photo taken" : "filmed"} ${VIEW_TEXT[check.view] ?? ""}` : "Couldn't be assessed"}
          </span>
        </span>
        {assessed && statuses.length > 0 ? <CheckStrip statuses={statuses} className="shrink-0" /> : <span className="hatch frame h-7 w-10 shrink-0 border border-line" aria-hidden="true" />}
      </Link>
    </li>
  );
}

export function Component() {
  const me = useMe();
  const workouts = useWorkouts(me.id);
  const analyses = useAnalyses(me.id);
  const exercises = useExercises();

  const names = useMemo(() => new Map((exercises.data ?? []).map((exercise) => [exercise.id, exercise.name])), [exercises.data]);

  const groups = useMemo(() => {
    const entries: Entry[] = [
      ...(workouts.data?.pages.flatMap((page) => page.data) ?? []).map((workout): Entry => ({ kind: "workout", date: workout.performed_on, id: workout.id, workout })),
      ...(analyses.data?.pages.flatMap((page) => page.data) ?? []).map((check): Entry => ({ kind: "check", date: check.created_on, id: check.id, check })),
    ];
    entries.sort((a, b) => (a.date === b.date ? b.id - a.id : b.date.localeCompare(a.date)));
    const byMonth = new Map<string, Entry[]>();
    for (const entry of entries) {
      const heading = monthHeading(entry.date);
      byMonth.set(heading, [...(byMonth.get(heading) ?? []), entry]);
    }
    return [...byMonth.entries()];
  }, [workouts.data, analyses.data]);

  const loading = workouts.isPending || analyses.isPending;
  const failed = workouts.error ?? analyses.error;

  const anyWorkouts = (workouts.data?.pages[0]?.data.length ?? 0) > 0;

  return (
    <>
      <div className="relative overflow-hidden">
        <div className="lamp [--lamp-x:85%] [--lamp-y:10%] [--lamp-w:55%] [--lamp-h:100%]" />
        <div className="gutter relative pb-10 pt-24">
          <ProgressTabs />
          <Headline size="l" lines={["Your history."]} />
          {anyWorkouts && <p className="muted measure mt-3 hidden sm:block">In a workout, each bar is one set, as tall as it came to its target.</p>}
        </div>
      </div>

      <div className="sheet gutter pb-[calc(var(--dock-space)+2rem)] pt-10 sm:pt-14">
      {loading && <Developing lines={5} className="max-w-xl" />}
      {failed && (
        <ErrorPanel
          error={failed}
          onRetry={() => {
            workouts.refetch();
            analyses.refetch();
          }}
        />
      )}

      {!loading && !failed && groups.length === 0 && (
        <div className="measure">
          <p className="title mb-2">Nothing logged yet</p>
          <p className="muted mb-5">Your workouts and form checks will appear here.</p>
          <div className="flex flex-wrap gap-3">
            <Link to="/plan" viewTransition className="btn btn-primary">
              See my week
            </Link>
            <Link to="/check" viewTransition className="btn btn-quiet">
              Check my form
            </Link>
          </div>
        </div>
      )}

      <div className="flex flex-col gap-12">
        {groups.map(([month, entries]) => (
          <section key={month} aria-labelledby={`month-${month}`} className="grid gap-x-12 gap-y-1 lg:grid-cols-[minmax(11rem,0.3fr)_minmax(0,1fr)]">
            <h2 id={`month-${month}`} className="title lg:sticky lg:top-6 lg:self-start lg:pt-3">
              {month}
            </h2>
            <ul className="min-w-0">{entries.map((entry) => (entry.kind === "workout" ? <WorkoutRow key={`w${entry.id}`} workout={entry.workout} names={names} /> : <CheckRow key={`c${entry.id}`} check={entry.check} />))}</ul>
          </section>
        ))}
      </div>

      {(workouts.hasNextPage || analyses.hasNextPage) && (
        <button
          type="button"
          className="btn btn-quiet mt-10"
          disabled={workouts.isFetchingNextPage || analyses.isFetchingNextPage}
          onClick={() => {
            if (workouts.hasNextPage) workouts.fetchNextPage();
            if (analyses.hasNextPage) analyses.fetchNextPage();
          }}
        >
          Show earlier entries
        </button>
      )}
      </div>
    </>
  );
}
