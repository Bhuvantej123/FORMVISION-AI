// Draws the skeleton and joint readouts over the video. Every number shown comes from the API.
import type { CheckStatus, PoseTrack } from "@/api/types";

import { pointAt, sideOf, type Point, type Side } from "./frames";
import { seriesValueText, type Readout, type ReadoutShape } from "./readouts";

export interface OverlayColours {
  ink: string;
  shade: string;
  good: string;
  borderline: string;
  issue: string;
}

export interface OverlayScene {
  track: PoseTrack;
  /** The near side is drawn strongly. Null when both sides face the camera. */
  nearSide: Side | null;
  readouts: Readout[];
  statuses: Map<string, CheckStatus>;
  valueOf: (series: string, index: number) => number | null | undefined;
  unitOf: (series: string) => string | undefined;
  colours: OverlayColours;
}

export interface OverlayToggles {
  skeleton: boolean;
  angles: boolean;
  trail: boolean;
}

export interface OverlayMoment {
  index: number;
  playing: boolean;
  /** The frames of the current rep, drawn as a full exposure while paused. */
  repFrames: [number, number] | null;
  emphasis: string | null;
}

const LOW_CONFIDENCE = 0.5;
const TRAIL_STEPS = 9;
const TRAIL_STRIDE = 2;

function colourFor(status: CheckStatus | undefined, colours: OverlayColours): string {
  if (status === "possible_issue") return colours.issue;
  if (status === "borderline") return colours.borderline;
  return colours.ink;
}

function drawBones(ctx: CanvasRenderingContext2D, scene: OverlayScene, frame: number[], w: number, h: number) {
  const { track, nearSide, colours } = scene;
  const scale = Math.max(0.7, Math.min(w, h) / 620);

  const edges = track.edges.map(([a, b]) => {
    const pa = pointAt(frame, a);
    const pb = pointAt(frame, b);
    const sideA = sideOf(a);
    const far = nearSide !== null && sideA === sideOf(b) && sideA !== nearSide;
    return { pa, pb, far, low: Math.min(pa.visibility, pb.visibility) < LOW_CONFIDENCE };
  });

  const stroke = (filter: (edge: (typeof edges)[number]) => boolean) => {
    ctx.beginPath();
    for (const edge of edges) {
      if (!filter(edge)) continue;
      ctx.moveTo(edge.pa.x * w, edge.pa.y * h);
      ctx.lineTo(edge.pb.x * w, edge.pb.y * h);
    }
    ctx.stroke();
  };

  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  // A dark edge under every line keeps it readable on any footage.
  ctx.strokeStyle = colours.shade;
  ctx.lineWidth = 6 * scale;
  ctx.globalAlpha = 0.55;
  stroke((edge) => !edge.low && !edge.far);

  ctx.strokeStyle = colours.ink;
  ctx.globalAlpha = 1;
  ctx.lineWidth = 3 * scale;
  stroke((edge) => !edge.low && !edge.far);

  ctx.globalAlpha = 0.6;
  ctx.lineWidth = 2 * scale;
  stroke((edge) => !edge.low && edge.far);

  // A body part the model could not see clearly is dashed, so it is never mistaken for a measurement.
  ctx.setLineDash([5 * scale, 6 * scale]);
  ctx.globalAlpha = 0.5;
  ctx.lineWidth = 1.75 * scale;
  stroke((edge) => edge.low);
  ctx.setLineDash([]);
  ctx.globalAlpha = 1;

  ctx.fillStyle = colours.ink;
  const seen = new Set<number>();
  for (const [a, b] of track.edges) {
    for (const landmark of [a, b]) {
      if (seen.has(landmark)) continue;
      seen.add(landmark);
      const point = pointAt(frame, landmark);
      if (point.visibility < LOW_CONFIDENCE) continue;
      const far = nearSide !== null && sideOf(landmark) !== nearSide;
      ctx.globalAlpha = far ? 0.55 : 1;
      ctx.beginPath();
      ctx.arc(point.x * w, point.y * h, (far ? 2.5 : 3.5) * scale, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  ctx.globalAlpha = 1;
}

function drawGhost(ctx: CanvasRenderingContext2D, scene: OverlayScene, frame: number[], w: number, h: number) {
  ctx.beginPath();
  for (const [a, b] of scene.track.edges) {
    const pa = pointAt(frame, a);
    const pb = pointAt(frame, b);
    if (Math.min(pa.visibility, pb.visibility) < LOW_CONFIDENCE) continue;
    if (scene.nearSide !== null && sideOf(a) === sideOf(b) && sideOf(a) !== scene.nearSide) continue;
    ctx.moveTo(pa.x * w, pa.y * h);
    ctx.lineTo(pb.x * w, pb.y * h);
  }
  ctx.stroke();
}

/** Past moments as fading exposures. While paused inside a rep, the whole rep is exposed at once. */
function drawTrail(ctx: CanvasRenderingContext2D, scene: OverlayScene, moment: OverlayMoment, w: number, h: number) {
  const { track, colours } = scene;
  ctx.strokeStyle = colours.ink;
  ctx.lineCap = "round";
  ctx.lineWidth = Math.max(1, Math.min(w, h) / 480);

  if (!moment.playing && moment.repFrames) {
    const [start, end] = moment.repFrames;
    const stride = Math.max(1, Math.round((end - start) / 16));
    for (let index = start; index <= end; index += stride) {
      const frame = track.frames[index];
      if (!frame) continue;
      ctx.globalAlpha = 0.28;
      drawGhost(ctx, scene, frame, w, h);
    }
  } else {
    for (let step = TRAIL_STEPS; step >= 1; step--) {
      const frame = track.frames[moment.index - step * TRAIL_STRIDE];
      if (!frame) continue;
      ctx.globalAlpha = 0.34 * (1 - step / (TRAIL_STEPS + 1));
      drawGhost(ctx, scene, frame, w, h);
    }
  }
  ctx.globalAlpha = 1;
}

function drawChip(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, colour: string, shade: string, fontSize: number, w: number, h: number) {
  ctx.font = `640 ${fontSize}px "Archivo Variable", sans-serif`;
  const textWidth = ctx.measureText(text).width;
  const padX = fontSize * 0.5;
  const boxW = textWidth + padX * 2;
  const boxH = fontSize * 1.55;
  const left = Math.min(w - boxW - 4, Math.max(4, x - boxW / 2));
  const top = Math.min(h - boxH - 4, Math.max(4, y - boxH / 2));
  ctx.fillStyle = shade;
  ctx.globalAlpha = 0.86;
  ctx.beginPath();
  ctx.roundRect(left, top, boxW, boxH, boxH / 2);
  ctx.fill();
  ctx.globalAlpha = 1;
  ctx.fillStyle = colour;
  ctx.textAlign = "left";
  ctx.textBaseline = "middle";
  ctx.fillText(text, left + padX, top + boxH / 2 + fontSize * 0.04);
}

const usable = (...points: Point[]) => points.every((point) => point.visibility >= LOW_CONFIDENCE);

function drawReadout(ctx: CanvasRenderingContext2D, shape: ReadoutShape, frame: number[], text: string, colour: string, shade: string, emphasised: boolean, w: number, h: number) {
  const unit = Math.min(w, h);
  const fontSize = Math.max(12, Math.min(19, unit / 34));
  ctx.lineCap = "round";

  if (shape.kind === "joint") {
    const a = pointAt(frame, shape.a);
    const b = pointAt(frame, shape.b);
    const c = pointAt(frame, shape.c);
    if (!usable(a, b, c)) return;
    const bx = b.x * w;
    const by = b.y * h;
    const toA = Math.atan2(a.y * h - by, a.x * w - bx);
    const toC = Math.atan2(c.y * h - by, c.x * w - bx);
    let sweep = toC - toA;
    while (sweep > Math.PI) sweep -= Math.PI * 2;
    while (sweep < -Math.PI) sweep += Math.PI * 2;
    const reach = Math.min(Math.hypot(a.x * w - bx, a.y * h - by), Math.hypot(c.x * w - bx, c.y * h - by));
    const radius = Math.max(16, Math.min(unit * 0.11, reach * 0.55));

    ctx.beginPath();
    ctx.moveTo(bx, by);
    ctx.arc(bx, by, radius, toA, toA + sweep, sweep < 0);
    ctx.closePath();
    ctx.fillStyle = colour;
    ctx.globalAlpha = 0.24;
    ctx.fill();
    ctx.globalAlpha = 1;
    ctx.beginPath();
    ctx.arc(bx, by, radius, toA, toA + sweep, sweep < 0);
    ctx.strokeStyle = colour;
    ctx.lineWidth = emphasised ? 4 : 2.5;
    ctx.stroke();

    // The value sits outside the angle, so it doesn't cover the arc.
    const middle = toA + sweep / 2;
    drawChip(ctx, text, bx - Math.cos(middle) * (radius * 0.35 + fontSize * 2), by - Math.sin(middle) * (radius * 0.35 + fontSize * 1.5), colour, shade, fontSize, w, h);
    if (emphasised) drawRing(ctx, bx, by, radius + 8, colour);
    return;
  }

  if (shape.kind === "lean") {
    const top = pointAt(frame, shape.top);
    const pivot = pointAt(frame, shape.pivot);
    if (!usable(top, pivot)) return;
    const px = pivot.x * w;
    const py = pivot.y * h;
    const length = Math.hypot(top.x * w - px, top.y * h - py);
    const toTop = Math.atan2(top.y * h - py, top.x * w - px);
    const up = -Math.PI / 2;
    let sweep = toTop - up;
    while (sweep > Math.PI) sweep -= Math.PI * 2;
    while (sweep < -Math.PI) sweep += Math.PI * 2;

    ctx.setLineDash([4, 6]);
    ctx.strokeStyle = colour;
    ctx.lineWidth = 1.5;
    ctx.globalAlpha = 0.8;
    ctx.beginPath();
    ctx.moveTo(px, py);
    ctx.lineTo(px, py - length * 0.8);
    ctx.stroke();
    ctx.setLineDash([]);

    const radius = length * 0.45;
    ctx.globalAlpha = 0.2;
    ctx.fillStyle = colour;
    ctx.beginPath();
    ctx.moveTo(px, py);
    ctx.arc(px, py, radius, up, up + sweep, sweep < 0);
    ctx.closePath();
    ctx.fill();
    ctx.globalAlpha = 1;
    ctx.lineWidth = emphasised ? 4 : 2;
    ctx.beginPath();
    ctx.arc(px, py, radius, up, up + sweep, sweep < 0);
    ctx.stroke();

    const middle = up + sweep / 2;
    drawChip(ctx, text, px + Math.cos(middle) * (radius + fontSize * 1.2), py + Math.sin(middle) * (radius + fontSize * 1.2), colour, shade, fontSize, w, h);
    if (emphasised) drawRing(ctx, px, py, 16, colour);
    return;
  }

  const start = pointAt(frame, shape.start);
  const mid = pointAt(frame, shape.mid);
  const end = pointAt(frame, shape.end);
  if (!usable(start, mid, end)) return;

  // The straight body line, so hips off the line are plain to see.
  ctx.setLineDash([6, 7]);
  ctx.strokeStyle = colour;
  ctx.lineWidth = emphasised ? 3 : 2;
  ctx.globalAlpha = 0.95;
  ctx.beginPath();
  ctx.moveTo(start.x * w, start.y * h);
  ctx.lineTo(end.x * w, end.y * h);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.globalAlpha = 1;
  drawChip(ctx, text, mid.x * w, mid.y * h + fontSize * 2.2, colour, shade, fontSize, w, h);
  if (emphasised) drawRing(ctx, mid.x * w, mid.y * h, 18, colour);
}

function drawRing(ctx: CanvasRenderingContext2D, x: number, y: number, radius: number, colour: string) {
  ctx.strokeStyle = colour;
  ctx.lineWidth = 2;
  ctx.globalAlpha = 0.9;
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, Math.PI * 2);
  ctx.stroke();
  ctx.globalAlpha = 1;
}

export function drawOverlay(ctx: CanvasRenderingContext2D, scene: OverlayScene, moment: OverlayMoment, toggles: OverlayToggles, w: number, h: number) {
  ctx.clearRect(0, 0, w, h);
  const frame = scene.track.frames[moment.index];
  if (toggles.trail) drawTrail(ctx, scene, moment, w, h);
  if (!frame) return;
  if (toggles.skeleton) drawBones(ctx, scene, frame, w, h);
  if (toggles.angles) {
    for (const readout of scene.readouts) {
      const value = scene.valueOf(readout.series, moment.index);
      if (value == null) continue;
      const colour = colourFor(scene.statuses.get(readout.series), scene.colours);
      const emphasised = moment.emphasis === readout.series;
      drawReadout(ctx, readout.shape(frame), frame, seriesValueText(readout.series, value, scene.unitOf(readout.series)), colour, scene.colours.shade, emphasised, w, h);
    }
  }
}

/** Your own rep as a motion plate: real frames fanned out in time, with the deepest moment strongest. */
export function drawRepPlate(ctx: CanvasRenderingContext2D, scene: OverlayScene, range: [number, number], bottom: number, sourceW: number, sourceH: number, w: number, h: number) {
  const { track } = scene;
  ctx.clearRect(0, 0, w, h);
  const samples = 11;
  const indices = Array.from({ length: samples }, (_, i) => Math.round(range[0] + ((range[1] - range[0]) * i) / (samples - 1)));
  if (!indices.includes(bottom)) indices[Math.floor(samples / 2)] = bottom;
  indices.sort((a, b) => a - b);

  let minX = Infinity;
  let maxX = -Infinity;
  let minY = Infinity;
  let maxY = -Infinity;
  for (const index of indices) {
    const frame = track.frames[index];
    if (!frame) continue;
    for (const [a, b] of track.edges) {
      for (const landmark of [a, b]) {
        const point = pointAt(frame, landmark);
        if (point.visibility < LOW_CONFIDENCE) continue;
        minX = Math.min(minX, point.x * sourceW);
        maxX = Math.max(maxX, point.x * sourceW);
        minY = Math.min(minY, point.y * sourceH);
        maxY = Math.max(maxY, point.y * sourceH);
      }
    }
  }
  if (!Number.isFinite(minX)) return false;

  const pad = 12;
  const spread = w * 0.42;
  const scale = Math.min((w - pad * 2 - spread) / Math.max(1, maxX - minX), (h - pad * 2) / Math.max(1, maxY - minY));
  const offsetY = (h - (maxY - minY) * scale) / 2 - minY * scale;
  const baseX = pad + (w - pad * 2 - spread - (maxX - minX) * scale) / 2 - minX * scale;

  ctx.strokeStyle = scene.colours.ink;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  indices.forEach((index, k) => {
    const frame = track.frames[index];
    if (!frame) return;
    const shift = baseX + (spread * k) / (indices.length - 1);
    const strongest = index === bottom;
    ctx.globalAlpha = strongest ? 1 : 0.2 + 0.2 * (k / indices.length);
    ctx.lineWidth = strongest ? 2 : 1;
    ctx.beginPath();
    for (const [a, b] of track.edges) {
      const pa = pointAt(frame, a);
      const pb = pointAt(frame, b);
      if (Math.min(pa.visibility, pb.visibility) < LOW_CONFIDENCE) continue;
      if (scene.nearSide !== null && sideOf(a) === sideOf(b) && sideOf(a) !== scene.nearSide) continue;
      ctx.moveTo(shift + pa.x * sourceW * scale, offsetY + pa.y * sourceH * scale);
      ctx.lineTo(shift + pb.x * sourceW * scale, offsetY + pb.y * sourceH * scale);
    }
    ctx.stroke();
  });
  ctx.globalAlpha = 1;
  return true;
}

/** One pose, fitted to a small canvas. Used for the timeline's scrub preview. */
export function drawPoseThumb(ctx: CanvasRenderingContext2D, track: PoseTrack, frame: number[], nearSide: Side | null, sourceW: number, sourceH: number, w: number, h: number, colour: string) {
  let minX = Infinity;
  let maxX = -Infinity;
  let minY = Infinity;
  let maxY = -Infinity;
  for (const [a, b] of track.edges) {
    for (const landmark of [a, b]) {
      const point = pointAt(frame, landmark);
      minX = Math.min(minX, point.x * sourceW);
      maxX = Math.max(maxX, point.x * sourceW);
      minY = Math.min(minY, point.y * sourceH);
      maxY = Math.max(maxY, point.y * sourceH);
    }
  }
  const pad = 10;
  const scale = Math.min((w - pad * 2) / Math.max(1, maxX - minX), (h - pad * 2) / Math.max(1, maxY - minY));
  const offsetX = (w - (maxX - minX) * scale) / 2 - minX * scale;
  const offsetY = (h - (maxY - minY) * scale) / 2 - minY * scale;
  ctx.strokeStyle = colour;
  ctx.lineCap = "round";
  ctx.lineWidth = 1.75;
  ctx.beginPath();
  for (const [a, b] of track.edges) {
    const pa = pointAt(frame, a);
    const pb = pointAt(frame, b);
    if (Math.min(pa.visibility, pb.visibility) < LOW_CONFIDENCE) continue;
    if (nearSide !== null && sideOf(a) === sideOf(b) && sideOf(a) !== nearSide) continue;
    ctx.moveTo(offsetX + pa.x * sourceW * scale, offsetY + pa.y * sourceH * scale);
    ctx.lineTo(offsetX + pb.x * sourceW * scale, offsetY + pb.y * sourceH * scale);
  }
  ctx.stroke();
}

export function readColours(element: Element): OverlayColours {
  const style = getComputedStyle(element);
  const read = (name: string) => style.getPropertyValue(name).trim();
  return { ink: read("--ink"), shade: read("--theatre"), good: read("--good"), borderline: read("--borderline"), issue: read("--issue") };
}
