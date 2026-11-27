import clsx from "clsx";
import { Search } from "lucide-react";
import { useDeferredValue, useMemo, useState } from "react";
import { Link } from "react-router";

import { useExercises } from "@/api/hooks";
import type { ExerciseOut, Pattern } from "@/api/types";
import { Headline } from "@/design/Headline";
import { ExerciseFigure } from "@/design/ExerciseFigure";
import { DifficultyFrames, MotionGlyph } from "@/design/MotionGlyph";
import { Developing, ErrorPanel } from "@/design/States";
import { useMe } from "@/lib/activeProfile";

const PATTERN_ORDER: { pattern: Pattern; title: string }[] = [
  { pattern: "squat", title: "Squats" },
  { pattern: "hinge", title: "Hip hinges" },
  { pattern: "push", title: "Pushing" },
  { pattern: "pull", title: "Pulling" },
  { pattern: "lunge", title: "Lunges" },
  { pattern: "core", title: "Core" },
  { pattern: "cardio", title: "Cardio" },
  { pattern: "balance", title: "Balance" },
  { pattern: "mobility", title: "Flexibility and mobility" },
];

function ExerciseRow({ exercise }: { exercise: ExerciseOut }) {
  const unsuitable = exercise.suitable === false;
  return (
    <li>
      <Link to={`/library/${exercise.id}`} viewTransition className="group flex items-baseline gap-4 border-b border-line py-4 transition-colors duration-150 hover:border-line-strong">
        <ExerciseFigure exerciseId={exercise.id} pattern={exercise.pattern} size={40} className={clsx("self-start", unsuitable && "text-ink-3")} />
        <span className="min-w-0 flex-1">
          <span className={clsx("title block transition-transform duration-200 ease-out group-hover:translate-x-1.5", unsuitable && "text-ink-3")} style={{ viewTransitionName: `exercise-${exercise.id}` }}>
            {exercise.name}
          </span>
          <span className="muted mt-0.5 block text-[0.92rem] leading-snug">
            {exercise.target_muscles.slice(0, 3).join(", ")}
            {unsuitable && <span className="block">Not suggested for your profile</span>}
          </span>
        </span>
        <span className="flex shrink-0 flex-col items-end gap-2">
          <DifficultyFrames level={exercise.difficulty} />
          {exercise.form_check && <span className="label faint">Form check</span>}
        </span>
      </Link>
    </li>
  );
}

export function Component() {
  const me = useMe();
  const exercises = useExercises(me.id);
  const [search, setSearch] = useState("");
  const [onlySuitable, setOnlySuitable] = useState(false);
  const [onlyCheck, setOnlyCheck] = useState(false);
  const deferred = useDeferredValue(search.trim().toLowerCase());

  const groups = useMemo(() => {
    const list = (exercises.data ?? []).filter((exercise) => {
      if (onlySuitable && exercise.suitable === false) return false;
      if (onlyCheck && !exercise.form_check) return false;
      if (!deferred) return true;
      return [exercise.name, exercise.category, ...exercise.target_muscles].some((text) => text.toLowerCase().includes(deferred));
    });
    return PATTERN_ORDER.map((group) => ({ ...group, items: list.filter((exercise) => exercise.pattern === group.pattern).sort((a, b) => a.difficulty - b.difficulty) })).filter((group) => group.items.length > 0);
  }, [exercises.data, deferred, onlySuitable, onlyCheck]);

  const total = groups.reduce((sum, group) => sum + group.items.length, 0);

  return (
    <div className="relative overflow-x-clip">
      <div className="lamp [--lamp-x:88%] [--lamp-y:0%] [--lamp-w:52%] [--lamp-h:38%]" />
      <div className="gutter relative pb-[calc(var(--dock-space)+2rem)] pt-24">
      <Headline lines={["Exercises."]} className="mb-6" />
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <label className="relative w-full max-w-sm">
          <span className="sr-only">Search exercises</span>
          <Search size={18} aria-hidden="true" className="faint absolute left-4 top-1/2 -translate-y-1/2" />
          <input type="search" value={search} placeholder="Search by name or muscle" onChange={(event) => setSearch(event.target.value)} className="field !pl-11" />
        </label>
        <button type="button" className="chip" aria-pressed={onlySuitable} onClick={() => setOnlySuitable((value) => !value)}>
          Suits me
        </button>
        <button type="button" className="chip" aria-pressed={onlyCheck} onClick={() => setOnlyCheck((value) => !value)}>
          Has a form check
        </button>
      </div>
      <p className="faint mb-10 text-[0.92rem]" aria-live="polite">
        {exercises.isPending ? "Loading" : `${total} ${total === 1 ? "exercise" : "exercises"}.${total > 0 ? " Bars show difficulty." : ""}`}
      </p>

      {exercises.isPending && <Developing lines={6} className="max-w-2xl" />}
      {exercises.error && <ErrorPanel error={exercises.error} onRetry={() => exercises.refetch()} />}

      {exercises.data && total === 0 && (
        <div className="measure">
          <p className="title mb-2">Nothing matches that</p>
          <p className="muted mb-4">Try a muscle such as "glutes", or clear the filters.</p>
          <button
            type="button"
            className="btn btn-quiet btn-small"
            onClick={() => {
              setSearch("");
              setOnlySuitable(false);
              setOnlyCheck(false);
            }}
          >
            Clear search and filters
          </button>
        </div>
      )}

      <div className="flex flex-col gap-14">
        {groups.map((group) => (
          <section key={group.pattern} aria-labelledby={`group-${group.pattern}`} className="grid gap-x-10 gap-y-4 lg:grid-cols-[17rem_minmax(0,1fr)]">
            <div className="group flex items-center gap-4 self-start lg:sticky lg:top-6">
              <MotionGlyph pattern={group.pattern} size={56} />
              <h2 id={`group-${group.pattern}`} className="title">
                {group.title}
              </h2>
            </div>
            <ul className="grid gap-x-10 sm:grid-cols-2">
              {group.items.map((exercise) => (
                <ExerciseRow key={exercise.id} exercise={exercise} />
              ))}
            </ul>
          </section>
        ))}
      </div>
      </div>
    </div>
  );
}
