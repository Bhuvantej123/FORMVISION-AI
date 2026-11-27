/**
 * One parametric human figure for every exercise illustration.
 *
 * Every figure shares the same segment lengths and stroke widths, so proportions and visual weight match
 * across the set. A pose is only a set of segment directions. Angles are in degrees on screen:
 * 0 points up, 90 points forward (the figure faces right), 180 points down, 270 points back.
 */

export type Vec = [number, number];
export type View = "side" | "front";

/** Upper segment, lower segment, and optional overrides: foreshortening factors and the foot direction. */
export type LimbSpec = [number, number] | [number, number, { k?: [number, number]; foot?: number }];

export interface Pose {
  view?: View;
  torso: number;
  head?: number;
  /** Side view only: how far the spine bows toward the back (positive) or the front (negative). */
  arch?: number;
  /** Front view only: shoulder width factor, below 1 when the upper body is turned. */
  twist?: number;
  /** Side view: [near, far]. Front view: [screen left, screen right]. */
  arms: [LimbSpec, LimbSpec];
  legs: [LimbSpec, LimbSpec];
}

export type JointName =
  | "hip" | "neck" | "head"
  | "shoulder0" | "elbow0" | "wrist0" | "hip0" | "knee0" | "ankle0" | "toe0"
  | "shoulder1" | "elbow1" | "wrist1" | "hip1" | "knee1" | "ankle1" | "toe1";

export type Joints = Record<JointName, Vec>;

export type Layer = "far" | "body" | "near";

export interface Segment {
  d: string;
  width: number;
  layer: Layer;
  ends: Vec[];
}

export interface Body {
  joints: Joints;
  segments: Segment[];
  torsoFill?: Vec[];
  head: { c: Vec; r: number };
}

const L = {
  torso: 15.5,
  shoulderDrop: 1.6,
  neck: 2.2,
  headR: 3.7,
  upperArm: 9.4,
  forearm: 8.8,
  thigh: 12.6,
  shin: 12.4,
  foot: 4.2,
  frontFoot: 2.6,
  shoulderHalf: 5.4,
  hipHalf: 3.1,
};

export const WIDTH = {
  torso: 6.4,
  frontTorso: 2.4,
  neck: 2.8,
  upperArm: 3.2,
  forearm: 2.7,
  thigh: 4.0,
  shin: 3.3,
  foot: 2.4,
};

export function dir(degrees: number): Vec {
  const r = (degrees * Math.PI) / 180;
  return [Math.sin(r), -Math.cos(r)];
}

export const add = (a: Vec, b: Vec, k = 1): Vec => [a[0] + b[0] * k, a[1] + b[1] * k];

const f = (v: number) => (Math.round(v * 100) / 100).toString();
export const line = (a: Vec, b: Vec) => `M${f(a[0])} ${f(a[1])}L${f(b[0])} ${f(b[1])}`;

function opts(spec: LimbSpec) {
  const extra = spec.length === 3 ? spec[2] : {};
  return { u: spec[0], l: spec[1], k: extra.k ?? [1, 1], foot: extra.foot };
}

/** Lay a pose out with the mid-hip at the origin. */
export function layout(pose: Pose): Body {
  const view = pose.view ?? "side";
  const hip: Vec = [0, 0];
  const up = dir(pose.torso);
  const neck = add(hip, up, L.torso);
  const shoulderMid = add(hip, up, L.torso - L.shoulderDrop);
  const headAngle = pose.head ?? pose.torso;
  const neckTop = add(neck, dir(headAngle), L.neck);
  const head = { c: add(neck, dir(headAngle), L.neck + L.headR), r: L.headR };

  const across = dir(pose.torso + 90);
  const shoulders: [Vec, Vec] = view === "front"
    ? [add(shoulderMid, across, -L.shoulderHalf * (pose.twist ?? 1)), add(shoulderMid, across, L.shoulderHalf * (pose.twist ?? 1))]
    : [shoulderMid, shoulderMid];
  const hips: [Vec, Vec] = view === "front" ? [add(hip, across, -L.hipHalf), add(hip, across, L.hipHalf)] : [hip, hip];

  const segments: Segment[] = [];
  const joints: Partial<Joints> = { hip, neck, head: head.c };
  const limbLayer = (i: number): Layer => (view === "front" || i === 0 ? "near" : "far");

  pose.legs.forEach((spec, i) => {
    const o = opts(spec);
    const knee = add(hips[i], dir(o.u), L.thigh * o.k[0]);
    const ankle = add(knee, dir(o.l), L.shin * o.k[1]);
    const footAngle = o.foot ?? (view === "front" ? o.l + (i === 0 ? 90 : -90) : o.l - 90);
    const toe = add(ankle, dir(footAngle), view === "front" ? L.frontFoot : L.foot);
    const layer = limbLayer(i);
    segments.push(
      { d: line(hips[i], knee), width: WIDTH.thigh, layer, ends: [hips[i], knee] },
      { d: line(knee, ankle), width: WIDTH.shin, layer, ends: [knee, ankle] },
      { d: line(ankle, toe), width: WIDTH.foot, layer, ends: [ankle, toe] },
    );
    Object.assign(joints, { [`hip${i}`]: hips[i], [`knee${i}`]: knee, [`ankle${i}`]: ankle, [`toe${i}`]: toe });
  });

  pose.arms.forEach((spec, i) => {
    const o = opts(spec);
    const elbow = add(shoulders[i], dir(o.u), L.upperArm * o.k[0]);
    const wrist = add(elbow, dir(o.l), L.forearm * o.k[1]);
    const layer = limbLayer(i);
    segments.push(
      { d: line(shoulders[i], elbow), width: WIDTH.upperArm, layer, ends: [shoulders[i], elbow] },
      { d: line(elbow, wrist), width: WIDTH.forearm, layer, ends: [elbow, wrist] },
    );
    Object.assign(joints, { [`shoulder${i}`]: shoulders[i], [`elbow${i}`]: elbow, [`wrist${i}`]: wrist });
  });

  let torsoFill: Vec[] | undefined;
  if (view === "front") {
    torsoFill = [shoulders[0], shoulders[1], hips[1], hips[0]];
  } else {
    const mid = add(hip, up, L.torso / 2);
    const bow = add(mid, dir(pose.torso - 90), (pose.arch ?? 0) * 2);
    const d = pose.arch
      ? `M${f(hip[0])} ${f(hip[1])}Q${f(bow[0])} ${f(bow[1])} ${f(neck[0])} ${f(neck[1])}`
      : line(hip, neck);
    segments.push({ d, width: WIDTH.torso, layer: "body", ends: [hip, neck, add(mid, dir(pose.torso - 90), pose.arch ?? 0)] });
  }
  segments.push({ d: line(neck, neckTop), width: WIDTH.neck, layer: "body", ends: [neck, neckTop] });

  return { joints: joints as Joints, segments, torsoFill, head };
}

/** The lowest and outermost points a body covers, including stroke thickness. */
export function extents(body: Body): Vec[] {
  const points: Vec[] = [];
  for (const s of body.segments) {
    for (const p of s.ends) {
      const r = s.width / 2;
      points.push([p[0] - r, p[1] - r], [p[0] + r, p[1] + r]);
    }
  }
  for (const p of body.torsoFill ?? []) points.push([p[0] - 1.2, p[1] - 1.2], [p[0] + 1.2, p[1] + 1.2]);
  const { c, r } = body.head;
  points.push([c[0] - r, c[1] - r], [c[0] + r, c[1] + r]);
  return points;
}

export function translate(body: Body, by: Vec): Body {
  const move = (p: Vec): Vec => [p[0] + by[0], p[1] + by[1]];
  const joints = Object.fromEntries(Object.entries(body.joints).map(([k, v]) => [k, move(v)])) as Joints;
  return {
    joints,
    segments: body.segments.map((s) => ({ ...s, d: shiftPath(s.d, by), ends: s.ends.map(move) })),
    torsoFill: body.torsoFill?.map(move),
    head: { c: move(body.head.c), r: body.head.r },
  };
}

function shiftPath(d: string, by: Vec): string {
  let index = 0;
  return d.replace(/-?\d+(\.\d+)?/g, (n) => f(Number(n) + by[index++ % 2]));
}
