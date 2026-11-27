import clsx from "clsx";
import { useMemo } from "react";
import { Link, useParams } from "react-router";

import { ApiFailure } from "@/api/client";
import { useExercise, useExercises } from "@/api/hooks";
import type { ExerciseOut } from "@/api/types";
import { ExerciseFigure } from "@/design/ExerciseFigure";
import { DifficultyFrames } from "@/design/MotionGlyph";
import { Developing, ErrorPanel } from "@/design/States";
import { useMe } from "@/lib/activeProfile";

const EQUIPMENT_TEXT: Record<string, string> = { none: "No equipment needed", home: "Needs home equipment", gym: "Needs a gym" };
const IMPACT_TEXT: Record<string, string> = { low: "Low impact", moderate: "Moderate impact", high: "High impact" };

/** Walk the easier and harder links to show the whole ladder this variation belongs to. */
function ladderFor(exercise: ExerciseOut, all: ExerciseOut[]): ExerciseOut[] {
  const byId = new Map(all.map((item) => [item.id, item]));
  const ladder = [exercise];
  const seen = new Set([exercise.id]);
  for (let step = exercise.easier ? byId.get(exercise.easier) : undefined; step && !seen.has(step.id); step = step.easier ? byId.get(step.easier) : undefined) {
    ladder.unshift(step);
    seen.add(step.id);
  }
  for (let step = exercise.harder ? byId.get(exercise.harder) : undefined; step && !seen.has(step.id); step = step.harder ? byId.get(step.harder) : undefined) {
    ladder.push(step);
    seen.add(step.id);
  }
  return ladder;
}

export function Component() {
  const { exerciseId = "" } = useParams();
  const me = useMe();
  const exercise = useExercise(exerciseId);
  const all = useExercises(me.id);
  const ladder = useMemo(() => (exercise.data && all.data ? ladderFor(exercise.data, all.data) : []), [exercise.data, all.data]);
  const suitability = all.data?.find((item) => item.id === exerciseId)?.suitable;

  if (exercise.isPending) {
    return (
      <div className="gutter pb-32 pt-28">
        <Developing lines={5} className="max-w-xl" />
      </div>
    );
  }
  if (exercise.error) {
    const gone = exercise.error instanceof ApiFailure && exercise.error.status === 404;
    return (
      <div className="gutter pb-32 pt-28">
        {gone ? (
          <>
            <p className="title mb-4">That exercise isn't in the library</p>
            <Link to="/library" viewTransition className="btn btn-primary">
              See all exercises
            </Link>
          </>
        ) : (
          <ErrorPanel error={exercise.error} onRetry={() => exercise.refetch()} />
        )}
      </div>
    );
  }

  const item = exercise.data;

  return (
    <>
      <div className="relative overflow-hidden">
        <div className="lamp [--lamp-x:82%] [--lamp-y:30%] [--lamp-w:50%]" />
        <div className="gutter relative pb-12 pt-24">
          <Link to="/library" viewTransition className="link subtitle tap">
            All exercises
          </Link>
          <div className="group mt-8 flex flex-wrap items-end justify-between gap-6">
            <h1 className="display-xl max-w-[14ch]" style={{ viewTransitionName: `exercise-${item.id}` }}>
              {item.name}
            </h1>
            <figure className="hidden flex-col items-center gap-1 sm:flex">
              <ExerciseFigure exerciseId={item.id} pattern={item.pattern} size={120} />
              <figcaption className="label faint">General position, not a form standard</figcaption>
            </figure>
          </div>
          <p className="muted mt-5 flex flex-wrap items-center gap-x-5 gap-y-1">
            <DifficultyFrames level={item.difficulty} />
            <span>{EQUIPMENT_TEXT[item.equipment]}</span>
            <span>{IMPACT_TEXT[item.impact]}</span>
          </p>
          {suitability === false && <p className="measure mt-5 rounded-xl border-[1.5px] border-line-strong p-4">This one isn't suggested for your profile, because of your age group, level, equipment or a limitation you told us about.</p>}
        </div>
      </div>

      <div className="sheet gutter pb-[calc(var(--dock-space)+2rem)] pt-12 sm:pt-16">
        <div className="grid gap-14 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)] lg:gap-20">
          <div className="flex flex-col gap-12">
            <section aria-labelledby="how">
              <h2 id="how" className="title mb-4">
                How to do it
              </h2>
              <p className="measure mb-6 text-[1.08rem]">{item.starting_position}</p>
              <ol className="flex flex-col gap-5">
                {item.steps.map((step, index) => (
                  <li key={step} className="grid grid-cols-[2.25rem_minmax(0,1fr)] gap-2">
                    <span className="num text-[1.7rem] font-[760] leading-[1.15]" aria-hidden="true">
                      {index + 1}
                    </span>
                    <span className="measure text-[1.08rem]">{step}</span>
                  </li>
                ))}
              </ol>
            </section>

            <section aria-labelledby="breathing">
              <h2 id="breathing" className="title mb-2">
                Breathing
              </h2>
              <p className="measure">{item.breathing}</p>
            </section>

            <section aria-labelledby="ladder">
              <h2 id="ladder" className="title mb-2">
                Easier and harder
              </h2>
              {ladder.length > 1 ? (
                <>
                  <p className="muted measure mb-5">Move along this ladder as you get stronger.</p>
                  <ol className="flex flex-col">
                    {ladder.map((step) => {
                      const here = step.id === item.id;
                      return (
                        <li key={step.id}>
                          <Link to={`/library/${step.id}`} viewTransition aria-current={here ? "page" : undefined} className={clsx("flex items-center justify-between gap-4 border-b border-line py-3", here ? "font-[650]" : "muted hover:text-ink")}>
                            <span className="subtitle">{step.name}</span>
                            <DifficultyFrames level={step.difficulty} />
                          </Link>
                        </li>
                      );
                    })}
                  </ol>
                </>
              ) : (
                <p className="muted measure">This one stands on its own, without easier or harder versions in the library.</p>
              )}
            </section>
          </div>

          <aside className="flex flex-col gap-12">
            <section aria-labelledby="muscles">
              <h2 id="muscles" className="title mb-2">
                What it works
              </h2>
              <p className="measure first-letter:uppercase">{item.target_muscles.join(", ")}</p>
            </section>

            <section aria-labelledby="mistakes">
              <h2 id="mistakes" className="title mb-3">
                Common mistakes
              </h2>
              <ul className="measure flex flex-col gap-2">
                {item.common_mistakes.map((mistake) => (
                  <li key={mistake}>{mistake}</li>
                ))}
              </ul>
            </section>

            <section aria-labelledby="safety">
              <h2 id="safety" className="title mb-3">
                Staying safe
              </h2>
              <ul className="measure flex flex-col gap-2">
                {item.safety_tips.map((tip) => (
                  <li key={tip}>{tip}</li>
                ))}
              </ul>
            </section>

            <section aria-labelledby="form-check">
              <h2 id="form-check" className="title mb-3">
                Form check
              </h2>
              {item.form_check ? (
                <>
                  <p className="muted measure mb-4">Film a set and FORMVISION will count your reps and check what the camera can see.</p>
                  <Link to={`/check?exercise=${item.form_check}`} viewTransition className="btn btn-primary">
                    Check my form
                  </Link>
                </>
              ) : (
                <p className="muted measure">Guidance only. Form checks aren't available for this exercise yet.</p>
              )}
            </section>
          </aside>
        </div>
      </div>
    </>
  );
}
