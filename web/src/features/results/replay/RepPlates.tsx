import clsx from "clsx";
import { useEffect, useMemo, useRef } from "react";

import type { AnalysisResult, RepInfo } from "@/api/types";
import { seconds } from "@/lib/format";

import { frameOfMs, type Side } from "./frames";
import { drawRepPlate, readColours, type OverlayScene } from "./overlay";
import { isSideView, primarySeries } from "./readouts";
import { useReplay } from "./ReplayContext";

const PLATE_W = 336;
const PLATE_H = 200;

/** Range of motion as a wedge on a half-circle protractor: how far the joint travelled, and where. */
function RangeWedge({ lowest, range }: { lowest: number; range: number }) {
  const point = (degrees: number, radius: number) => {
    const radians = ((180 - degrees) * Math.PI) / 180;
    return [36 + radius * Math.cos(radians), 36 - radius * Math.sin(radians)];
  };
  const low = Math.max(0, Math.min(180, lowest));
  const high = Math.max(low, Math.min(180, lowest + range));
  const [x1, y1] = point(low, 30);
  const [x2, y2] = point(high, 30);
  const large = high - low > 180 ? 1 : 0;
  return (
    <svg viewBox="0 0 72 40" width="72" height="40" aria-hidden="true" className="shrink-0">
      <path d="M6 36a30 30 0 0 1 60 0" fill="none" stroke="var(--line-strong)" strokeWidth="1.25" />
      <path d={`M36 36L${x1.toFixed(1)} ${y1.toFixed(1)}A30 30 0 ${large} 1 ${x2.toFixed(1)} ${y2.toFixed(1)}Z`} fill="var(--ink)" opacity="0.92" />
    </svg>
  );
}

function RepPlate({ rep, position, result, scene }: { rep: RepInfo; position: number; result: AnalysisResult; scene: Omit<OverlayScene, "colours"> }) {
  const { playRep, loopRep, activeRep, fps, frameCount } = useReplay();
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = PLATE_W * dpr;
    canvas.height = PLATE_H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    drawRepPlate(
      ctx,
      // Read here, once the plate is on the page: it always sits on the dark theatre.
      { ...scene, colours: readColours(canvas) },
      [frameOfMs(rep.start_ms, fps, frameCount), frameOfMs(rep.end_ms, fps, frameCount)],
      frameOfMs(rep.bottom_ms, fps, frameCount),
      result.quality.width,
      result.quality.height,
      PLATE_W,
      PLATE_H,
    );
  }, [rep, scene, result.quality.width, result.quality.height, fps, frameCount]);

  const range = rep.range_of_motion_deg;
  const primary = result.series?.series[primarySeries(result)];
  const lowest = useMemo(() => {
    if (!primary) return null;
    const start = frameOfMs(rep.start_ms, fps, frameCount);
    const end = frameOfMs(rep.end_ms, fps, frameCount);
    const known = primary.slice(start, end + 1).filter((value): value is number => value != null);
    return known.length ? Math.min(...known) : null;
  }, [primary, rep, fps, frameCount]);

  const looping = loopRep === position;
  const current = activeRep === position;

  return (
    <li className="w-[19rem] shrink-0 snap-start sm:w-[21rem]">
      <button
        type="button"
        onClick={() => playRep(position)}
        aria-pressed={looping}
        aria-label={`Rep ${rep.index}: ${looping ? "stop looping" : "play on a loop"}`}
        className={clsx("group block w-full overflow-hidden rounded-[1.25rem] border-[1.5px] bg-ground-deep text-left transition-colors duration-200", current || looping ? "border-ink" : "border-line hover:border-line-strong")}
      >
        <canvas ref={canvasRef} aria-hidden="true" className="block h-auto w-full" style={{ aspectRatio: `${PLATE_W} / ${PLATE_H}` }} />
      </button>
      <div className="mt-3 flex items-start justify-between gap-3">
        <div>
          <p className="subtitle">Rep {rep.index}</p>
          <p className="muted text-[0.9rem] leading-snug">
            {seconds(rep.duration_s)}: {seconds(rep.down_s)} down, {seconds(rep.up_s)} up
          </p>
        </div>
        {range != null && lowest != null ? (
          <div className="flex shrink-0 flex-col items-end">
            <RangeWedge lowest={lowest} range={range} />
            <p className="num mt-1 text-[1.02rem] font-[680] leading-none">{Math.round(range)}°</p>
          </div>
        ) : (
          <div title="Range of motion needs a side view" className="hatch h-10 w-[4.5rem] shrink-0 rounded-md border border-line" role="img" aria-label="Range of motion needs a side view" />
        )}
      </div>
    </li>
  );
}

export function rangeSentence(reps: RepInfo[]): string {
  const ranges = reps.map((rep) => rep.range_of_motion_deg).filter((value): value is number => value != null);
  if (ranges.length === 0) return "Range of motion needs a side view, so it wasn't measured from this angle.";
  const low = Math.round(Math.min(...ranges));
  const high = Math.round(Math.max(...ranges));
  return low === high ? `Range of motion was ${low}° on every rep.` : `Range of motion ran from ${low}° to ${high}° across your reps.`;
}

/** A film strip of your own reps, each a real motion plate. Select one to watch it on a loop. */
export function RepPlates({ result }: { result: AnalysisResult }) {
  const reps = result.reps ?? [];
  const scene = useMemo<Omit<OverlayScene, "colours"> | null>(() => {
    if (!result.pose_track) return null;
    return {
      track: result.pose_track,
      nearSide: isSideView(result) ? ((result.side as Side) ?? "left") : null,
      readouts: [],
      statuses: new Map(),
      valueOf: () => null,
      unitOf: () => undefined,
    };
  }, [result]);

  if (!scene || reps.length === 0) return null;
  return (
    <ul className="-mx-[var(--gutter)] flex snap-x scroll-px-[var(--gutter)] gap-4 overflow-x-auto px-[var(--gutter)] pb-3 [scrollbar-width:thin]" aria-label="Your reps">
      {reps.map((rep, position) => (
        <RepPlate key={rep.index} rep={rep} position={position} result={result} scene={scene} />
      ))}
    </ul>
  );
}
