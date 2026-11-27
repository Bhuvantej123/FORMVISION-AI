import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { ExerciseFigure } from "@/design/ExerciseFigure";

import library from "../../../../content/exercises.json";
import { compose } from "./compose";
import { FIGURES } from "./poses";
import { WIDTH } from "./skeleton";

const exercises = library.exercises as { id: string; name: string; pattern: string }[];

function transformed(model: ReturnType<typeof compose>, p: [number, number]): [number, number] {
  const [, tx, ty, s] = /translate\((\S+) (\S+)\) scale\((\S+)\)/.exec(model.transform)!.map(Number);
  return [tx + s * p[0], ty + s * p[1]];
}

describe("exercise figures", () => {
  it("cover every library exercise, and nothing else", () => {
    expect(Object.keys(FIGURES).sort()).toEqual(exercises.map((e) => e.id).sort());
  });

  it("all lay out to finite numbers that fit inside the icon", () => {
    for (const [id, spec] of Object.entries(FIGURES)) {
      const model = compose(spec);
      const points = [...model.body.segments.flatMap((s) => s.ends), model.body.head.c, ...model.back.flatMap((p) => p.points), ...model.front.flatMap((p) => p.points)];
      for (const point of points) {
        const [x, y] = transformed(model, point);
        expect(Number.isFinite(x) && Number.isFinite(y), id).toBe(true);
        expect(x, `${id} x`).toBeGreaterThanOrEqual(0);
        expect(x, `${id} x`).toBeLessThanOrEqual(64);
        expect(y, `${id} y`).toBeGreaterThanOrEqual(0);
        expect(y, `${id} y`).toBeLessThanOrEqual(64);
      }
    }
  });

  it("rest on the floor where the position says they do, without sinking into it", () => {
    const problems: string[] = [];
    for (const [id, spec] of Object.entries(FIGURES)) {
      const model = compose(spec);
      for (const joint of spec.contacts ?? []) {
        // A joint's centre sits above the floor by up to its stroke's half-width; the head by its radius.
        const allowed = (joint === "head" ? model.body.head.r : joint === "hip" ? WIDTH.torso / 2 : WIDTH.thigh / 2) + 1.6;
        const gap = model.floorY - model.body.joints[joint][1];
        if (gap < -0.01 || gap > allowed) problems.push(`${id}: ${joint} is ${gap.toFixed(1)} above the floor`);
      }
    }
    expect(problems).toEqual([]);
  });

  it("only leave the floor for a jump", () => {
    const airborne = Object.entries(FIGURES).filter(([, spec]) => !spec.contacts?.length).map(([id]) => id);
    expect(airborne).toEqual(["jump_squat"]);
  });

  it("are all different from each other", () => {
    const drawn = new Map<string, string>();
    for (const e of exercises) {
      const svg = renderToStaticMarkup(createElement(ExerciseFigure, { exerciseId: e.id, pattern: e.pattern as never })).replace(/data-figure="[^"]*"/, "");
      expect(drawn.get(svg), `${e.id} looks the same as ${drawn.get(svg)}`).toBeUndefined();
      drawn.set(svg, e.id);
    }
  });

  it("falls back to the movement pattern's mark for an exercise without a figure", () => {
    const svg = renderToStaticMarkup(createElement(ExerciseFigure, { exerciseId: "not_in_the_library", pattern: "squat" }));
    expect(svg).toContain("glyph-line");
    expect(svg).not.toContain("data-figure");
  });
});
