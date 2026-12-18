// Pure helpers for the live screen, kept apart so they can be tested without a camera.
import type { AnalysisResult, LiveCue } from "@/api/types";

export const CAPTURE_LONG_SIDE = 640;
export const COUNTDOWN_S = 10;
/** The first seconds can't be judged yet: the pipeline needs a little movement first. */
export const WARM_UP_S = 2;

/** The size frames are sent at: no larger than needed, same shape as the camera, even numbers.
 *  The long side is limited, so an upright phone sends no more than a laptop webcam does. */
export function captureSize(videoW: number, videoH: number, longSide = CAPTURE_LONG_SIDE): { w: number; h: number } {
  if (videoW <= 0 || videoH <= 0) return { w: 0, h: 0 };
  const scale = Math.min(1, longSide / Math.max(videoW, videoH));
  const even = (n: number) => Math.max(2, 2 * Math.round((n * scale) / 2));
  return { w: even(videoW), h: even(videoH) };
}

/** Front: the screen side, shown like a mirror. Back: the main phone camera, shown as it is. */
export type Facing = "user" | "environment";

export const otherCamera = (facing: Facing): Facing => (facing === "user" ? "environment" : "user");

/** Which camera really opened. A phone says so; a webcam doesn't, and is treated as a front camera. */
export function openedCamera(reported: string | undefined, requested: Facing, isPhone: boolean): Facing {
  if (reported === "user" || reported === "environment") return reported;
  return isPhone ? requested : "user";
}

export interface LiveStatus {
  /** One short sentence for the person exercising. */
  line: string;
  /** Whether the set so far can be judged. */
  judging: boolean;
}

/** What to tell the person right now, from the latest judgement of the set so far. */
export function liveStatus(result: AnalysisResult | null, elapsedS: number): LiveStatus {
  if (!result || elapsedS < WARM_UP_S) return { line: "Getting ready. Get into position.", judging: false };
  if (result.status === "ok") {
    const angle = result.view.kind === "oblique" ? " Turn fully side-on for the joint checks." : "";
    return { line: `Tracking you from ${viewName(result.view.kind)}.${angle}`, judging: true };
  }
  return { line: result.reasons[0] ?? "This can't be judged yet. Check the camera position.", judging: false };
}

function viewName(kind: string): string {
  if (kind === "side") return "the side";
  if (kind === "front") return "the front";
  return "an in-between angle";
}

/** The big number: reps so far, or seconds held. */
export function liveCount(result: AnalysisResult | null, mode: "reps" | "hold"): { value: string; unit: string } {
  if (mode === "hold") {
    const held = result?.status === "ok" ? (result.hold?.duration_s ?? 0) : 0;
    return { value: String(Math.floor(held)), unit: "s held" };
  }
  const reps = result?.status === "ok" ? (result.rep_count ?? 0) : 0;
  return { value: String(reps), unit: reps === 1 ? "rep" : "reps" };
}

export function cueText(cue: LiveCue): string {
  return cue.rep ? `Rep ${cue.rep}: ${cue.cue}` : cue.cue;
}
