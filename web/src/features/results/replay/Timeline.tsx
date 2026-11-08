import clsx from "clsx";
import { scaleLinear } from "d3-scale";
import { line } from "d3-shape";
import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent as ReactPointerEvent } from "react";

import type { AnalysisResult } from "@/api/types";
import { timecode } from "@/lib/format";
import { useMedia } from "@/lib/useMedia";

import type { Side } from "./frames";
import { drawPoseThumb, readColours } from "./overlay";
import { isSideView, primarySeries, SERIES_LABELS, seriesValueText, timelineChoices } from "./readouts";
import { useReplay } from "./ReplayContext";

const TOP = 22;
const BOTTOM = 24;

const THUMB_W = 112;
const THUMB_H = 92;

/** Hovering the timeline previews your pose at that moment, with the reading from the backend. */
function ScrubPreview({ result, index, x, width, value, series, unit }: { result: AnalysisResult; index: number; x: number; width: number; value: number | null | undefined; series: string; unit: string | undefined }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const fps = result.quality.fps || 30;

  useEffect(() => {
    const element = canvas.current;
    const ctx = element?.getContext("2d");
    const frame = result.pose_track?.frames[index];
    if (!element || !ctx || !result.pose_track) return;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    element.width = THUMB_W * dpr;
    element.height = THUMB_H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, THUMB_W, THUMB_H);
    if (frame) drawPoseThumb(ctx, result.pose_track, frame, isSideView(result) ? ((result.side as Side) ?? "left") : null, result.quality.width, result.quality.height, THUMB_W, THUMB_H, readColours(element).ink);
  }, [index, result]);

  const left = Math.max(0, Math.min(width - THUMB_W, x - THUMB_W / 2));
  return (
    <>
      <div className="pointer-events-none absolute inset-y-0 w-px bg-line-strong" style={{ left: x }} />
      <div className="pointer-events-none absolute bottom-full z-20 mb-2 overflow-hidden rounded-xl border border-line-strong bg-ground-deep shadow-xl" style={{ left, width: THUMB_W }}>
        <canvas ref={canvas} aria-hidden="true" style={{ width: THUMB_W, height: THUMB_H }} className="block" />
        <p className="flex items-baseline justify-between gap-2 px-2.5 pb-1.5 text-[0.82rem]">
          <span className="num text-ink-2">{timecode(index / fps)}</span>
          <span className="num font-[680]">{value == null ? "No reading" : unit === "deg" ? seriesValueText(series, value, unit) : ""}</span>
        </p>
      </div>
    </>
  );
}

/** The whole clip at a glance: one measurement over time, reps as bands, findings as pins. Drag to scrub. */
export function Timeline({ result }: { result: AnalysisResult }) {
  const { subscribe, seekFraction, seekMs, activeRep, durationS, playRep, loopRep } = useReplay();
  const series = result.series!;
  const reps = result.reps ?? [];
  // Shorter on a laptop with little height, so the video and the whole timeline share one screen.
  const HEIGHT = useMedia("(min-width: 1024px) and (max-height: 760px)") ? 92 : 124;
  const choices = useMemo(() => timelineChoices(result), [result]);
  const [chosen, setChosen] = useState(() => primarySeries(result));
  const [width, setWidth] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const playhead = useRef<HTMLDivElement>(null);
  const slider = useRef<HTMLDivElement>(null);
  const dragging = useRef(false);
  const [hover, setHover] = useState<{ x: number; index: number } | null>(null);

  useEffect(() => {
    const element = box.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const durationMs = durationS * 1000;
  const values = series.series[chosen] ?? [];
  const unit = series.units[chosen];

  const { path, x, y, low, high, gaps } = useMemo(() => {
    const known = values.filter((value): value is number => value != null);
    const minimum = known.length ? Math.min(...known) : 0;
    const maximum = known.length ? Math.max(...known) : 1;
    const span = maximum - minimum || 1;
    const scaleX = scaleLinear().domain([0, durationMs]).range([0, Math.max(1, width)]);
    const scaleY = scaleLinear().domain([minimum - span * 0.06, maximum + span * 0.06]).range([HEIGHT - BOTTOM, TOP]);
    const times = series.timestamps_ms;
    const stride = Math.max(1, Math.floor(values.length / Math.max(200, width)));
    const points: [number, number | null][] = [];
    for (let i = 0; i < values.length; i += stride) points.push([times[i], values[i]]);
    const generator = line<[number, number | null]>()
      .defined((point) => point[1] != null)
      .x((point) => scaleX(point[0]))
      .y((point) => scaleY(point[1] as number));

    // Stretches with no reading are hatched, so missing data is never drawn as if it were measured.
    const missing: [number, number][] = [];
    let start: number | null = null;
    values.forEach((value, i) => {
      if (value == null && start === null) start = times[i];
      if (value != null && start !== null) {
        missing.push([start, times[i]]);
        start = null;
      }
    });
    if (start !== null) missing.push([start, durationMs]);

    return { path: generator(points) ?? "", x: scaleX, y: scaleY, low: minimum, high: maximum, gaps: missing };
  }, [values, width, durationMs, series.timestamps_ms, HEIGHT]);

  useEffect(
    () =>
      subscribe((time) => {
        if (playhead.current) playhead.current.style.transform = `translateX(${(time / Math.max(0.001, durationS)) * width}px)`;
        if (slider.current) {
          slider.current.setAttribute("aria-valuenow", time.toFixed(1));
          slider.current.setAttribute("aria-valuetext", `${timecode(time)} of ${timecode(durationS)}`);
        }
      }),
    [subscribe, durationS, width],
  );

  const seekFromPointer = (event: ReactPointerEvent<HTMLDivElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    seekFraction((event.clientX - rect.left) / rect.width);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const now = Number(slider.current?.getAttribute("aria-valuenow") ?? 0);
    const jump = (seconds: number) => {
      event.preventDefault();
      seekFraction((now + seconds) / durationS);
    };
    if (event.key === "ArrowRight") jump(0.5);
    else if (event.key === "ArrowLeft") jump(-0.5);
    else if (event.key === "PageUp") jump(5);
    else if (event.key === "PageDown") jump(-5);
    else if (event.key === "Home") jump(-now);
    else if (event.key === "End") jump(durationS - now);
  };

  const pins = (result.checks ?? []).filter((check) => check.evidence_ms != null && (check.status === "possible_issue" || check.status === "borderline"));

  return (
    <div className="flex flex-col gap-2.5">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        {choices.length > 1 ? (
          <div role="group" aria-label="Measurement to show" className="flex flex-wrap gap-1">
            {choices.map((name) => (
              <button key={name} type="button" className="chip chip-soft" aria-pressed={chosen === name} onClick={() => setChosen(name)}>
                {SERIES_LABELS[name] ?? name}
              </button>
            ))}
          </div>
        ) : (
          <p className="subtitle">{SERIES_LABELS[chosen] ?? chosen} over time</p>
        )}
        {values.length > 0 && unit === "deg" && (
          <p className="label text-ink-2">
            <span className="num text-[0.95rem]">{seriesValueText(chosen, low, unit)}</span> to <span className="num text-[0.95rem]">{seriesValueText(chosen, high, unit)}</span>
          </p>
        )}
      </div>

      <div
        ref={slider}
        role="slider"
        tabIndex={0}
        aria-label="Replay position. Reps are shown as bands."
        aria-valuemin={0}
        aria-valuemax={Number(durationS.toFixed(1))}
        aria-valuenow={0}
        onKeyDown={onKeyDown}
        onPointerDown={(event) => {
          dragging.current = true;
          event.currentTarget.setPointerCapture(event.pointerId);
          seekFromPointer(event);
        }}
        onPointerMove={(event) => {
          if (dragging.current) seekFromPointer(event);
          if (event.pointerType === "mouse") {
            const rect = event.currentTarget.getBoundingClientRect();
            const fraction = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
            setHover({ x: fraction * rect.width, index: Math.round(fraction * (values.length - 1)) });
          }
        }}
        onPointerLeave={() => setHover(null)}
        onPointerUp={() => {
          dragging.current = false;
        }}
        className="relative touch-none select-none rounded-xl bg-ink/[0.045]"
        style={{ height: HEIGHT, cursor: "ew-resize" }}
      >
        <div ref={box} className="absolute inset-0">
          {width > 0 && (
            <svg width={width} height={HEIGHT} aria-hidden="true" className="absolute inset-0 overflow-hidden rounded-xl">
              <defs>
                <pattern id="no-reading" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                  <line x1="0" y1="0" x2="0" y2="7" stroke="var(--na)" strokeWidth="1.4" opacity="0.5" />
                </pattern>
              </defs>
              {reps.map((rep, i) => (
                <g key={rep.index}>
                  <rect x={x(rep.start_ms)} y={0} width={Math.max(1, x(rep.end_ms) - x(rep.start_ms))} height={HEIGHT} fill="var(--ink)" opacity={activeRep === i ? 0.17 : 0.07} className="transition-opacity duration-200" />
                  <line x1={x(rep.bottom_ms)} x2={x(rep.bottom_ms)} y1={TOP} y2={HEIGHT - BOTTOM} stroke="var(--ink)" strokeWidth="1" strokeDasharray="2 4" opacity="0.4" />
                  <text x={(x(rep.start_ms) + x(rep.end_ms)) / 2} y={HEIGHT - 8} textAnchor="middle" fill="var(--ink-2)" className={clsx("num text-[13px] font-[620]", loopRep === i && "underline")}>
                    {rep.index}
                  </text>
                </g>
              ))}
              {result.hold && <rect x={x(result.hold.start_ms)} y={0} width={Math.max(1, x(result.hold.end_ms) - x(result.hold.start_ms))} height={HEIGHT} fill="var(--ink)" opacity="0.09" />}
              {gaps.map(([from, to]) => (
                <rect key={from} x={x(from)} y={0} width={Math.max(1, x(to) - x(from))} height={HEIGHT} fill="url(#no-reading)" />
              ))}
              {chosen === "hip_sag" && <line x1={0} x2={width} y1={y(0)} y2={y(0)} stroke="var(--ink)" strokeWidth="1" strokeDasharray="5 6" opacity="0.5" />}
              <path d={path} fill="none" stroke="var(--ink)" strokeWidth="2.25" strokeLinejoin="round" strokeLinecap="round" />
              {pins.map((check) => (
                <path key={check.id} d="M0 -6 6 0 0 6 -6 0Z" transform={`translate(${x(check.evidence_ms!)} 12)`} fill={check.status === "possible_issue" ? "var(--issue)" : "var(--borderline)"}>
                  <title>{check.title}</title>
                </path>
              ))}
            </svg>
          )}
          {hover && !dragging.current && <ScrubPreview result={result} index={hover.index} x={hover.x} width={width} value={values[hover.index]} series={chosen} unit={unit} />}
          <div ref={playhead} className="pointer-events-none absolute inset-y-0 left-0 w-0.5 bg-ink will-change-transform" style={{ boxShadow: "0 0 12px var(--ink)" }}>
            <span className="absolute -left-[5px] top-0 size-3 rounded-full bg-ink" />
          </div>
        </div>
      </div>

      {reps.length > 1 && (
        <div role="group" aria-label="Jump to a rep" className="flex flex-wrap gap-1 sm:hidden">
          {reps.map((rep, i) => (
            <button key={rep.index} type="button" className="chip chip-soft num min-w-[2.75rem] justify-center" aria-pressed={activeRep === i} onClick={() => seekMs(rep.start_ms)} onDoubleClick={() => playRep(i)}>
              {rep.index}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
