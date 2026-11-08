import clsx from "clsx";
import { useEffect, useRef } from "react";

import { MOTIONS, type MotionAsset, type MotionName } from "./motions";

interface MotionFieldProps {
  motion: MotionName;
  /** Where the figure's feet stand, as fractions of the canvas. */
  anchor?: [number, number];
  /** Standing height as a share of canvas height. */
  heightShare?: number;
  /** How many ghost exposures trail behind the figure. */
  echoes?: number;
  /** Frames of time between exposures. */
  lag?: number;
  /** Distance between exposures, as a share of canvas width. */
  spacing?: number;
  strength?: number;
  /** Moving the pointer spreads or tightens the exposures, like changing the strobe rate. */
  interactive?: boolean;
  className?: string;
}

const MAX_DPR = 1.5;
const FRAME_MS = 1000 / 30;
const CROSSFADE_MS = 700;

function wrap(value: number, size: number) {
  return ((value % size) + size) % size;
}

function samplePose(asset: MotionAsset, phase: number, out: Float32Array) {
  const count = asset.frames.length;
  const position = wrap(phase, count);
  const first = Math.floor(position);
  const mix = position - first;
  const a = asset.frames[first];
  const b = asset.frames[(first + 1) % count];
  for (let i = 0; i < a.length; i++) out[i] = a[i] + (b[i] - a[i]) * mix;
}

interface Layout {
  width: number;
  height: number;
  groundX: number;
  groundY: number;
  scale: number;
  gap: number;
}

function drawFigure(ctx: CanvasRenderingContext2D, asset: MotionAsset, pose: Float32Array, originX: number, layout: Layout) {
  ctx.beginPath();
  for (const [a, b] of asset.bones) {
    ctx.moveTo(originX + pose[a * 2] * layout.scale, layout.groundY - pose[a * 2 + 1] * layout.scale);
    ctx.lineTo(originX + pose[b * 2] * layout.scale, layout.groundY - pose[b * 2 + 1] * layout.scale);
  }
  ctx.stroke();
}

/**
 * The frieze: real human motion drawn as strobed exposures stepping across the page, with time as
 * distance, like a Marey chronophotograph. The one piece of ambient motion in the app. It pauses
 * offscreen and in hidden tabs, and becomes a still plate under reduced motion.
 */
export function MotionField({
  motion,
  anchor = [0.76, 0.84],
  heightShare = 0.62,
  echoes = 12,
  lag = 3.2,
  spacing = 0.052,
  strength = 1,
  interactive = false,
  className,
}: MotionFieldProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const motionRef = useRef(motion);
  motionRef.current = motion;

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    let ink = getComputedStyle(canvas).color;
    let current: MotionAsset = MOTIONS[motionRef.current];
    let currentName = motionRef.current;
    let previous: MotionAsset | null = null;
    let fadeStart = 0;
    let layout: Layout = { width: 0, height: 0, groundX: 0, groundY: 0, scale: 1, gap: 0 };
    const pose = new Float32Array(64);
    let spread = 1;
    let targetSpread = 1;
    let targetX = 0;
    let targetY = 0;
    let shiftX = 0;
    let shiftY = 0;
    let frame = 0;
    let last = 0;
    let clock = 0;
    let onScreen = true;

    const measure = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(MAX_DPR, window.devicePixelRatio || 1);
      canvas.width = Math.round(rect.width * dpr);
      canvas.height = Math.round(rect.height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      layout = {
        width: rect.width,
        height: rect.height,
        groundX: rect.width * anchor[0],
        groundY: rect.height * anchor[1],
        scale: rect.height * heightShare,
        gap: Math.max(26, rect.width * spacing),
      };
    };

    const paintAsset = (asset: MotionAsset, time: number, fade: number) => {
      const phase = time * asset.fps;
      const gap = layout.gap * spread;
      ctx.strokeStyle = ink;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      for (let k = echoes; k >= 1; k--) {
        samplePose(asset, phase - k * lag, pose);
        const age = k / (echoes + 1);
        ctx.globalAlpha = strength * fade * 0.42 * Math.pow(1 - age, 1.5);
        ctx.lineWidth = 1.25;
        drawFigure(ctx, asset, pose, layout.groundX - k * gap, layout);
      }
      samplePose(asset, phase, pose);
      ctx.globalAlpha = strength * fade;
      ctx.lineWidth = 2.75;
      drawFigure(ctx, asset, pose, layout.groundX, layout);

      // Joints and head of the leading figure only.
      ctx.fillStyle = ink;
      const dot = 3.2;
      ctx.beginPath();
      for (let j = 1; j < asset.joints.length; j++) {
        const x = layout.groundX + pose[j * 2] * layout.scale;
        const y = layout.groundY - pose[j * 2 + 1] * layout.scale;
        ctx.moveTo(x + dot, y);
        ctx.arc(x, y, dot, 0, Math.PI * 2);
      }
      ctx.fill();
      ctx.beginPath();
      ctx.lineWidth = 2.25;
      ctx.arc(layout.groundX + pose[0] * layout.scale, layout.groundY - pose[1] * layout.scale, layout.scale * 0.058, 0, Math.PI * 2);
      ctx.stroke();
    };

    const paintGround = () => {
      // The plate's time scale: one tick per exposure along the ground.
      const gap = layout.gap * spread;
      ctx.strokeStyle = ink;
      ctx.globalAlpha = strength * 0.22;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(0, layout.groundY + 8);
      ctx.lineTo(layout.width, layout.groundY + 8);
      for (let k = 0; k <= echoes; k++) {
        const x = layout.groundX - k * gap;
        ctx.moveTo(x, layout.groundY + 8);
        ctx.lineTo(x, layout.groundY + 16);
      }
      ctx.stroke();
    };

    const paint = (now: number) => {
      ctx.clearRect(0, 0, layout.width, layout.height);
      paintGround();
      const fade = previous ? Math.min(1, (now - fadeStart) / CROSSFADE_MS) : 1;
      if (previous) {
        paintAsset(previous, clock, 1 - fade);
        if (fade >= 1) previous = null;
      }
      paintAsset(current, clock, fade);
      ctx.globalAlpha = 1;
    };

    const paintStill = () => {
      ink = getComputedStyle(canvas).color;
      current = MOTIONS[motionRef.current];
      previous = null;
      clock = current.frames.length / current.fps / 2;
      paint(performance.now());
    };

    const tick = (now: number) => {
      frame = requestAnimationFrame(tick);
      if (now - last < FRAME_MS) return;
      const dt = Math.min(0.1, (now - last) / 1000);
      last = now;
      clock += dt;
      spread += (targetSpread - spread) * 0.07;
      if (interactive) {
        shiftX += (targetX - shiftX) * 0.06;
        shiftY += (targetY - shiftY) * 0.06;
        canvas.style.transform = `translate3d(${(-shiftX * 16).toFixed(2)}px, ${(-shiftY * 9).toFixed(2)}px, 0)`;
        const host = canvas.parentElement;
        host?.style.setProperty("--lamp-shift-x", `${(shiftX * 46).toFixed(1)}px`);
        host?.style.setProperty("--lamp-shift-y", `${(shiftY * 30).toFixed(1)}px`);
      }
      if (motionRef.current !== currentName) {
        previous = current;
        current = MOTIONS[motionRef.current];
        currentName = motionRef.current;
        fadeStart = now;
      }
      paint(now);
    };

    const start = () => {
      cancelAnimationFrame(frame);
      if (reduced.matches) {
        paintStill();
      } else if (onScreen && document.visibilityState === "visible") {
        last = performance.now();
        frame = requestAnimationFrame(tick);
      }
    };

    const resize = new ResizeObserver(() => {
      measure();
      if (reduced.matches) paintStill();
      else paint(performance.now());
    });
    resize.observe(canvas);

    const visibility = new IntersectionObserver(([entry]) => {
      onScreen = entry.isIntersecting;
      start();
    });
    visibility.observe(canvas);

    const themeWatch = new MutationObserver(() => {
      ink = getComputedStyle(canvas).color;
      if (reduced.matches) paintStill();
    });
    themeWatch.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

    const onPointer = (event: PointerEvent) => {
      if (event.pointerType !== "mouse") return;
      targetSpread = 0.72 + (event.clientX / window.innerWidth) * 0.65;
      targetX = event.clientX / window.innerWidth - 0.5;
      targetY = event.clientY / window.innerHeight - 0.5;
    };
    if (interactive) window.addEventListener("pointermove", onPointer, { passive: true });
    document.addEventListener("visibilitychange", start);
    reduced.addEventListener("change", start);
    canvas.addEventListener("redraw", paintStill);

    measure();
    start();

    return () => {
      cancelAnimationFrame(frame);
      canvas.removeEventListener("redraw", paintStill);
      resize.disconnect();
      visibility.disconnect();
      themeWatch.disconnect();
      window.removeEventListener("pointermove", onPointer);
      document.removeEventListener("visibilitychange", start);
      reduced.removeEventListener("change", start);
    };
    // The canvas restarts only if its composition changes. Changing motion crossfades in the loop.
  }, [anchor[0], anchor[1], heightShare, echoes, lag, spacing, strength, interactive]);

  // Under reduced motion a new motion cannot crossfade, so it redraws as a still plate.
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      canvasRef.current?.dispatchEvent(new Event("redraw"));
    }
  }, [motion]);

  return <canvas ref={canvasRef} aria-hidden="true" className={clsx("pointer-events-none absolute inset-0 h-full w-full text-ink", className)} />;
}
