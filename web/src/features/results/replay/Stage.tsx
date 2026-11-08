import { Pause, Play, Repeat, StepBack, StepForward } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";

import type { AnalysisResult } from "@/api/types";
import { timecode } from "@/lib/format";

import { frameOfMs, type Side } from "./frames";
import { drawOverlay, readColours, type OverlayScene, type OverlayToggles } from "./overlay";
import { isSideView, readoutsFor, seriesValueText, statusBySeries } from "./readouts";
import { useReplay } from "./ReplayContext";

const SPEEDS = [
  { value: 0.25, label: "¼×" },
  { value: 0.5, label: "½×" },
  { value: 1, label: "1×" },
];

const AMBIENT_EVERY_FRAMES = 5;

function useScene(result: AnalysisResult, host: HTMLElement | null): OverlayScene | null {
  return useMemo(() => {
    if (!result.pose_track || !host) return null;
    const series = result.series;
    return {
      track: result.pose_track,
      nearSide: isSideView(result) ? ((result.side as Side) ?? "left") : null,
      readouts: readoutsFor(result),
      statuses: statusBySeries(result.checks ?? []),
      valueOf: (name, index) => series?.series[name]?.[index],
      unitOf: (name) => series?.units[name],
      colours: readColours(host),
    };
  }, [result, host]);
}

/** The video, with the skeleton drawn on the exact frame the browser presents. */
export function Stage({ result, src }: { result: AnalysisResult; src: string }) {
  const replay = useReplay();
  const { subscribe, attachVideo, emphasis, togglePlay, stepFrames, activeRep, loopRep, setLoopRep, fps, frameCount } = replay;
  const [host, setHost] = useState<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const ambientRef = useRef<HTMLCanvasElement>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const scene = useScene(result, host);
  const [toggles, setToggles] = useState<OverlayToggles>({ skeleton: true, angles: true, trail: true });

  const live = useRef({ index: 0, toggles, emphasis, activeRep, size: { w: 0, h: 0, dpr: 1 } });
  live.current.toggles = toggles;
  live.current.emphasis = emphasis;
  live.current.activeRep = activeRep;

  const reps = result.reps ?? [];
  const width = result.quality.width || 16;
  const height = result.quality.height || 9;

  const redraw = useRef<() => void>(() => undefined);
  redraw.current = () => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx || !scene) return;
    const { size, index, toggles: current, emphasis: highlighted, activeRep: rep } = live.current;
    ctx.setTransform(size.dpr, 0, 0, size.dpr, 0, 0);
    const target = rep !== null ? reps[rep] : null;
    const repFrames: [number, number] | null = target ? [frameOfMs(target.start_ms, fps, frameCount), frameOfMs(target.end_ms, fps, frameCount)] : null;
    drawOverlay(ctx, scene, { index, playing: !(videoRef.current?.paused ?? true), repFrames, emphasis: highlighted }, current, size.w, size.h);
    canvas.dataset.frame = String(index);
  };

  // Keep the canvas exactly the size of the video on screen.
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const observer = new ResizeObserver(([entry]) => {
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      const { width: w, height: h } = entry.contentRect;
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      live.current.size = { w, h, dpr };
      redraw.current();
    });
    observer.observe(canvas);
    return () => observer.disconnect();
  }, []);

  // The overlay follows the video's presented frames. A soft reflection of the footage lights the room.
  useEffect(() => {
    let counter = 0;
    return subscribe((_time, index) => {
      live.current.index = index;
      redraw.current();
      counter += 1;
      if (counter % AMBIENT_EVERY_FRAMES === 0 && videoRef.current && ambientRef.current) {
        ambientRef.current.getContext("2d")?.drawImage(videoRef.current, 0, 0, ambientRef.current.width, ambientRef.current.height);
      }
    });
  }, [subscribe]);

  useEffect(() => {
    redraw.current();
  }, [toggles, emphasis, activeRep, scene]);

  // Start playing, so the skeleton is the first thing you see. Not under reduced motion.
  const onLoaded = () => {
    const video = videoRef.current;
    if (!video) return;
    if (ambientRef.current) ambientRef.current.getContext("2d")?.drawImage(video, 0, 0, ambientRef.current.width, ambientRef.current.height);
    if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) void video.play().catch(() => undefined);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.target instanceof HTMLButtonElement && event.key === " ") return;
    if (event.key === " " || event.key === "k") {
      event.preventDefault();
      togglePlay();
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      stepFrames(-1);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      stepFrames(1);
    }
  };

  const flip = (key: keyof OverlayToggles) => setToggles((current) => ({ ...current, [key]: !current[key] }));
  const hasReadouts = (scene?.readouts.length ?? 0) > 0;

  return (
    <div ref={setHost} className="flex min-w-0 flex-col gap-3 short:gap-2" onKeyDown={onKeyDown}>
      <div className="stage-box relative mx-auto" style={{ width: `min(100%, calc(var(--stage-h) * ${(width / height).toFixed(4)}))` }}>
        <canvas ref={ambientRef} width={32} height={18} aria-hidden="true" className="pointer-events-none absolute -inset-[7%] h-[114%] w-[114%] opacity-70 blur-2xl" />
        <div className="relative overflow-hidden rounded-[var(--radius-stage)] bg-video shadow-[0_30px_90px_-30px_rgb(var(--shadow)/0.8)]" style={{ aspectRatio: `${width} / ${height}` }}>
          <video
            ref={(element) => {
              videoRef.current = element;
              attachVideo(element);
            }}
            src={src}
            muted
            loop
            playsInline
            preload="auto"
            onLoadedData={onLoaded}
            onClick={togglePlay}
            aria-label={`Your ${result.exercise_name} video. Press space to play or pause, and the arrow keys to move one frame.`}
            tabIndex={0}
            className="absolute inset-0 h-full w-full cursor-pointer object-contain"
          />
          <canvas ref={canvasRef} data-testid="overlay" aria-hidden="true" className="pointer-events-none absolute inset-0 h-full w-full" />
          {reps.length > 0 && (
            <p className="num pointer-events-none absolute left-3 top-3 rounded-full bg-theatre/80 px-3.5 py-1 text-[0.92rem] font-[640]" aria-hidden="true">
              {activeRep !== null ? `Rep ${activeRep + 1} of ${reps.length}` : `${reps.length} ${reps.length === 1 ? "rep" : "reps"}`}
            </p>
          )}
          {/* On the picture, so starting a loop never moves the controls under your pointer. */}
          {loopRep !== null && (
            <button type="button" className="chip absolute right-3 top-3" aria-pressed="true" onClick={() => setLoopRep(null)}>
              <Repeat size={15} aria-hidden="true" />
              Looping rep {loopRep + 1}. Stop
            </button>
          )}
        </div>
      </div>

      <Controls result={result} toggles={toggles} onFlip={flip} hasReadouts={hasReadouts} />
      {hasReadouts && <LiveReadouts result={result} />}
    </div>
  );
}

function Controls({ result, toggles, onFlip, hasReadouts }: { result: AnalysisResult; toggles: OverlayToggles; onFlip: (key: keyof OverlayToggles) => void; hasReadouts: boolean }) {
  const { playing, togglePlay, stepFrames, rate, setRate, subscribe, durationS } = useReplay();
  const clock = useRef<HTMLSpanElement>(null);

  useEffect(
    () =>
      subscribe((time) => {
        if (clock.current) clock.current.textContent = `${timecode(time)} / ${timecode(durationS)}`;
      }),
    [subscribe, durationS],
  );

  const toggleButton = (key: keyof OverlayToggles, label: string) => (
    <button key={key} type="button" className="chip chip-soft" aria-pressed={toggles[key]} onClick={() => onFlip(key)}>
      {label}
    </button>
  );

  return (
    <div className="stage-controls relative flex flex-wrap items-center gap-x-4 gap-y-2.5 short:gap-x-1.5">
      <div className="flex items-center gap-1.5">
        <button type="button" onClick={togglePlay} aria-label={playing ? "Pause" : "Play"} className="grid size-12 place-items-center rounded-full bg-ink text-ground transition-transform duration-150 active:scale-95">
          {playing ? <Pause size={20} fill="currentColor" aria-hidden="true" /> : <Play size={20} fill="currentColor" aria-hidden="true" />}
        </button>
        <button type="button" onClick={() => stepFrames(-1)} aria-label="Back one frame" className="grid size-11 place-items-center rounded-full border-[1.5px] border-line hover:border-line-strong">
          <StepBack size={17} aria-hidden="true" />
        </button>
        <button type="button" onClick={() => stepFrames(1)} aria-label="Forward one frame" className="grid size-11 place-items-center rounded-full border-[1.5px] border-line hover:border-line-strong">
          <StepForward size={17} aria-hidden="true" />
        </button>
      </div>

      <span ref={clock} className="num text-[0.98rem] font-[600] text-ink-2" aria-hidden="true">
        0:00 / {timecode(durationS)}
      </span>

      <div role="group" aria-label="Playback speed" className="flex gap-1">
        {SPEEDS.map((speed) => (
          <button key={speed.value} type="button" className="chip chip-soft num min-w-[2.9rem] justify-center short:min-w-[2.4rem]" aria-pressed={rate === speed.value} aria-label={`${speed.value} times speed`} onClick={() => setRate(speed.value)}>
            {speed.label}
          </button>
        ))}
      </div>

      <div role="group" aria-label="What to draw" className="flex flex-wrap gap-1 lg:ml-auto">
        {toggleButton("skeleton", "Skeleton")}
        {hasReadouts && toggleButton("angles", "Angles")}
        {toggleButton("trail", "Trail")}
      </div>

      <span className="sr-only">{result.exercise_name} replay controls</span>
    </div>
  );
}

/** Joint angles at the current frame, from the backend's measurements. Updated without re-rendering. */
function LiveReadouts({ result }: { result: AnalysisResult }) {
  const { subscribe } = useReplay();
  const readouts = useMemo(() => readoutsFor(result), [result]);
  const nodes = useRef<(HTMLSpanElement | null)[]>([]);
  const series = result.series;

  useEffect(
    () =>
      subscribe((_time, index) => {
        readouts.forEach((readout, position) => {
          const node = nodes.current[position];
          if (!node) return;
          const value = series?.series[readout.series]?.[index];
          node.textContent = value == null ? "No reading" : seriesValueText(readout.series, value, series?.units[readout.series]);
        });
      }),
    [subscribe, readouts, series],
  );

  return (
    <dl className="flex flex-wrap gap-x-7 gap-y-1 short:hidden">
      {readouts.map((readout, position) => (
        <div key={readout.series} className="flex items-baseline gap-2">
          <dt className="label text-ink-2">{readout.label}</dt>
          <dd
            ref={(node) => {
              nodes.current[position] = node as HTMLSpanElement | null;
            }}
            className="num min-w-[4ch] text-[1.5rem] font-[720] leading-none"
          >
            –
          </dd>
        </div>
      ))}
    </dl>
  );
}
