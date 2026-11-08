import clsx from "clsx";
import type { CSSProperties } from "react";

import type { Pattern } from "@/api/types";

type Path = string;

function polar(x: number, y: number, length: number, degrees: number): [number, number] {
  const radians = (degrees * Math.PI) / 180;
  return [x + length * Math.cos(radians), y + length * Math.sin(radians)];
}

const fmt = (value: number) => value.toFixed(1);
const segment = (x1: number, y1: number, x2: number, y2: number): Path => `M${fmt(x1)} ${fmt(y1)}L${fmt(x2)} ${fmt(y2)}`;

function steps(count: number, draw: (t: number) => Path): Path[] {
  return Array.from({ length: count }, (_, i) => draw(i / (count - 1)));
}

/**
 * One abstract mark per movement type: a small chronophotograph of the idea of that movement.
 * Deliberately not a picture of a body, so it can never show wrong form.
 */
const GLYPHS: Record<Pattern, Path[]> = {
  // A leg folding: ankle fixed, knee travels forward, hip drops.
  squat: steps(6, (t) => {
    const hipX = 22 - t * 6;
    const hipY = 8 + t * 16;
    const kneeX = 22 + t * 11;
    const kneeY = 24 + t * 3;
    return `M24 42L${fmt(kneeX)} ${fmt(kneeY)}L${fmt(hipX)} ${fmt(hipY)}`;
  }),
  // A torso tipping from the hip.
  hinge: steps(7, (t) => {
    const [x, y] = polar(16, 36, 30, -90 + t * 72);
    return segment(16, 36, x, y);
  }),
  // A straight body lowering in parallel steps.
  push: steps(6, (t) => segment(5, 39, 43, 14 + t * 21)),
  // Spokes drawn in toward a fixed anchor.
  pull: steps(7, (t) => {
    const [x, y] = polar(42, 24, 34, 145 + t * 70);
    return segment(42, 24, x, y);
  }),
  // A stride opening: hip drops between a front and back foot.
  lunge: steps(5, (t) => {
    const hipY = 10 + t * 16;
    const kneeY = 24 + t * 7;
    return `M38 42L${fmt(34 + t * 3)} ${fmt(kneeY)}L24 ${fmt(hipY)}L${fmt(15 - t * 3)} ${fmt(kneeY)}L9 42`;
  }),
  // A held line, barely trembling.
  core: steps(5, (t) => segment(5, 22 + t * 4, 43, 22 + t * 4)),
  // Repeated effort, as a stepping wave moving along.
  cardio: steps(4, (t) => {
    const shift = t * 9;
    return `M${fmt(4 + shift)} 34L${fmt(11 + shift)} 16L${fmt(18 + shift)} 34L${fmt(25 + shift)} 16L${fmt(32 + shift)} 34`;
  }),
  // A line swaying around its balance point.
  balance: steps(7, (t) => {
    const [x, y] = polar(24, 42, 34, -104 + t * 28);
    return segment(24, 42, x, y);
  }),
  // A joint sweeping through its whole range.
  mobility: steps(10, (t) => {
    const [x1, y1] = polar(24, 24, 8, -210 + t * 240);
    const [x2, y2] = polar(24, 24, 20, -210 + t * 240);
    return segment(x1, y1, x2, y2);
  }),
};

export function MotionGlyph({ pattern, size = 44, className }: { pattern: Pattern; size?: number; className?: string }) {
  const paths = GLYPHS[pattern];
  return (
    <svg viewBox="0 0 48 48" width={size} height={size} aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" className={clsx("shrink-0", className)}>
      {paths.map((d, i) => (
        <path key={i} d={d} className="glyph-line" style={{ "--i": i, "--rest": 0.22 + (0.78 * (i + 1)) / paths.length } as CSSProperties} />
      ))}
    </svg>
  );
}

/** Difficulty as frames in a strip: how far along the ladder this variation sits. */
export function DifficultyFrames({ level, className }: { level: number; className?: string }) {
  return (
    <span role="img" aria-label={`Difficulty ${level} of 4`} className={clsx("inline-flex items-end gap-[3px]", className)}>
      {[1, 2, 3, 4].map((step) => (
        <span key={step} className={clsx("frame w-[5px]", step <= level ? "bg-ink" : "bg-line")} style={{ height: 8 + step * 3 }} />
      ))}
    </span>
  );
}

export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={clsx("inline-flex items-center gap-2.5", className)}>
      <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
        <path d="M4 21 4 3" opacity=".3" />
        <path d="M4 21 9 4" opacity=".5" />
        <path d="M4 21 14 6" opacity=".75" />
        <path d="M4 21 19 11" />
      </svg>
      <span className="font-display text-[0.92rem] font-[680] tracking-[0.015em] [font-stretch:118%]">FORMVISION</span>
    </span>
  );
}
