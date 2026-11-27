import clsx from "clsx";

import type { Pattern } from "@/api/types";

import { type FigureModel, type Prop, compose } from "./figures/compose";
import { FIGURES } from "./figures/poses";
import type { Body } from "./figures/skeleton";
import { MotionGlyph } from "./MotionGlyph";

/**
 * A line figure in the general position of one exercise. It identifies the exercise; it is not a form
 * standard, and the form checks never compare anyone against it. Exercises without a figure fall back
 * to the abstract mark for their movement pattern.
 */
const cache = new Map<string, FigureModel>();

function model(exerciseId: string): FigureModel | null {
  const spec = FIGURES[exerciseId];
  if (!spec) return null;
  let found = cache.get(exerciseId);
  if (!found) {
    found = compose(spec);
    cache.set(exerciseId, found);
  }
  return found;
}

export function hasFigure(exerciseId: string): boolean {
  return exerciseId in FIGURES;
}

export function ExerciseFigure({ exerciseId, pattern, size = 44, className }: { exerciseId: string; pattern: Pattern; size?: number; className?: string }) {
  const figure = model(exerciseId);
  if (!figure) return <MotionGlyph pattern={pattern} size={size} className={className} />;
  return (
    <svg viewBox="0 0 64 64" width={size} height={size} aria-hidden="true" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" className={clsx("figure shrink-0", className)} data-figure={exerciseId}>
      <g transform={figure.transform}>
        <path d={figure.floor} strokeWidth={1.2} className="figure-floor" />
        {figure.back.map((prop, i) => <PropShape key={i} prop={prop} />)}
        {figure.ghost && (
          <g className="figure-ghost">
            <BodyShape body={figure.ghost} />
          </g>
        )}
        <BodyShape body={figure.body} />
        {figure.front.map((prop, i) => <PropShape key={i} prop={prop} />)}
      </g>
    </svg>
  );
}

function BodyShape({ body }: { body: Body }) {
  const far = body.segments.filter((s) => s.layer === "far");
  const rest = body.segments.filter((s) => s.layer !== "far");
  return (
    <>
      {far.length > 0 && (
        <g className="figure-far">
          {far.map((s, i) => <path key={i} d={s.d} strokeWidth={s.width} />)}
        </g>
      )}
      {body.torsoFill && <polygon points={body.torsoFill.map((p) => p.join(",")).join(" ")} fill="currentColor" strokeWidth={2.4} />}
      {rest.map((s, i) => <path key={i} d={s.d} strokeWidth={s.width} />)}
      <circle cx={body.head.c[0]} cy={body.head.c[1]} r={body.head.r} fill="currentColor" stroke="none" />
    </>
  );
}

function PropShape({ prop }: { prop: Prop }) {
  if (prop.style === "weight") return <path d={prop.d} fill="currentColor" stroke="none" className="figure-weight" />;
  return <path d={prop.d} strokeWidth={prop.style === "trace" ? 1.1 : 1.6} strokeDasharray={prop.style === "trace" ? "1.6 2.2" : undefined} className={prop.style === "trace" ? "figure-trace" : "figure-prop"} />;
}
