/**
 * Turn a figure description into something drawable: grounded on one floor line, with its props and an
 * optional faint "ghost" pose that shows where the movement comes from, fitted into a 64 by 64 frame.
 */

import { type Body, type JointName, type Joints, type Pose, type Vec, add, extents, layout, line, translate } from "./skeleton";

export type PropStyle = "prop" | "weight" | "trace";

export interface Prop {
  d: string;
  points: Vec[];
  style: PropStyle;
  /** Drawn over the body, such as a weight held in the near hand. */
  front?: boolean;
}

export interface FigureSpec {
  pose: Pose;
  /**
   * A faint second pose. With `align`, a ghost joint sits on a main-pose joint (one name for the same joint,
   * or [ghost joint, main joint]); otherwise the ghost stands on the floor under the main pose's hips.
   */
  ghost?: { pose: Pose; align?: JointName | [JointName, JointName] };
  /** Height above the floor, for a jump. */
  lift?: number;
  props?: (j: Joints, floor: number) => Prop[];
  /** Joints that rest on the floor in this position. A test checks the figure really touches it there. */
  contacts?: JointName[];
  /** Why a trainer should check this pose before it is relied on. */
  review?: string;
}

export interface FigureModel {
  transform: string;
  /** The floor's height in the body's own coordinates, before the transform. */
  floorY: number;
  floor: string;
  back: Prop[];
  front: Prop[];
  ghost?: Body;
  body: Body;
}

const FRAME = { centre: 32, floor: 59, width: 58, height: 54 };
/** Compact poses grow to fill the icon, but only this far, so body sizes stay close across the set. */
const MAX_SCALE = 1.35;

export function compose(spec: FigureSpec): FigureModel {
  const body = layout(spec.pose);
  const own = extents(body);
  const floor = Math.max(...own.map((p) => p[1])) + (spec.lift ?? 0);

  let ghost: Body | undefined;
  if (spec.ghost) {
    const raw = layout(spec.ghost.pose);
    if (spec.ghost.align) {
      const [ghostJoint, mainJoint] = typeof spec.ghost.align === "string" ? [spec.ghost.align, spec.ghost.align] : spec.ghost.align;
      const from = raw.joints[ghostJoint];
      const to = body.joints[mainJoint];
      ghost = translate(raw, [to[0] - from[0], to[1] - from[1]]);
    } else {
      const lowest = Math.max(...extents(raw).map((p) => p[1]));
      ghost = translate(raw, [body.joints.hip[0] - raw.joints.hip[0], floor - lowest]);
    }
  }

  const props = spec.props?.(body.joints, floor) ?? [];
  const points = [...own, ...(ghost ? extents(ghost) : []), ...props.flatMap((p) => p.points)];
  const minX = Math.min(...points.map((p) => p[0])) - 2;
  const maxX = Math.max(...points.map((p) => p[0])) + 2;
  const minY = Math.min(...points.map((p) => p[1]));
  const scale = Math.min(MAX_SCALE, FRAME.width / (maxX - minX), FRAME.height / (floor - minY));
  const cx = (minX + maxX) / 2;
  const tx = FRAME.centre - scale * cx;
  const ty = FRAME.floor - scale * floor;

  return {
    transform: `translate(${tx.toFixed(2)} ${ty.toFixed(2)}) scale(${scale.toFixed(3)})`,
    floorY: floor,
    floor: line([minX, floor], [maxX, floor]),
    back: props.filter((p) => !p.front),
    front: props.filter((p) => p.front),
    ghost,
    body,
  };
}

// ------------------------------------------------------------------ props, all in the figure's own coordinates

const lines = (pairs: [Vec, Vec][], style: PropStyle = "prop"): Prop => ({
  d: pairs.map(([a, b]) => line(a, b)).join(""),
  points: pairs.flat(),
  style,
});

/** A chair seen side-on. `back` is the side its backrest is on: -1 behind a figure facing right. */
export function chair(seatX: number, seatY: number, floor: number, back: 1 | -1 = -1): Prop {
  const rear = seatX + back * 6.5;
  const front = seatX - back * 5.5;
  return lines([[[rear, seatY], [front, seatY]], [[rear, seatY], [rear, floor]], [[front, seatY], [front, floor]], [[rear, seatY], [rear, seatY - 13]]]);
}

/** A box, step or low bench top seen side-on. */
export function box(x0: number, x1: number, top: number, floor: number): Prop {
  return lines([[[x0, floor], [x0, top]], [[x0, top], [x1, top]], [[x1, top], [x1, floor]]]);
}

/** A training bench: a pad on two legs. */
export function bench(x0: number, x1: number, top: number, floor: number): Prop {
  return lines([[[x0, top], [x1, top]], [[x0 + 2, top], [x0 + 2, floor]], [[x1 - 2, top], [x1 - 2, floor]]]);
}

export function wall(x: number, top: number, floor: number): Prop {
  return lines([[[x, top], [x, floor]]]);
}

/** A support such as a chair back or counter edge, with a short top. */
export function post(top: Vec, floor: number, cap = 3): Prop {
  return lines([[[top[0], top[1]], [top[0], floor]], [[top[0] - cap, top[1]], [top[0] + cap, top[1]]]]);
}

export function dumbbell(at: Vec, front = true): Prop {
  return { d: circle(at, 2.3), points: [add(at, [-2.3, -2.3]), add(at, [2.3, 2.3])], style: "weight", front };
}

/** A barbell seen end-on: a plate with the bar's end at its centre. */
export function plate(at: Vec, r = 5.4): Prop {
  return { d: circle(at, r) + circle(at, 0.9), points: [add(at, [-r, -r]), add(at, [r, r])], style: "prop" };
}

export function cable(a: Vec, b: Vec): Prop {
  return { ...lines([[a, b]]), style: "trace" };
}

/** A faint arc showing the path a body part travels. */
export function arc(from: Vec, via: Vec, to: Vec): Prop {
  const d = `M${from[0].toFixed(2)} ${from[1].toFixed(2)}Q${via[0].toFixed(2)} ${via[1].toFixed(2)} ${to[0].toFixed(2)} ${to[1].toFixed(2)}`;
  return { d, points: [from, via, to], style: "trace" };
}

function circle(c: Vec, r: number): string {
  return `M${(c[0] - r).toFixed(2)} ${c[1].toFixed(2)}a${r} ${r} 0 1 0 ${(2 * r).toFixed(2)} 0a${r} ${r} 0 1 0 ${(-2 * r).toFixed(2)} 0`;
}
