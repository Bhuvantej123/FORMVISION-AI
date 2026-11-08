// Mapping between video time and pose frames. Pure, so synchronisation can be tested directly.

export const LM = {
  nose: 0,
  leftShoulder: 11,
  rightShoulder: 12,
  leftElbow: 13,
  rightElbow: 14,
  leftWrist: 15,
  rightWrist: 16,
  leftHip: 23,
  rightHip: 24,
  leftKnee: 25,
  rightKnee: 26,
  leftAnkle: 27,
  rightAnkle: 28,
} as const;

export type Side = "left" | "right";
export type Joint = "shoulder" | "elbow" | "wrist" | "hip" | "knee" | "ankle";

export const jointIndex = (joint: Joint, side: Side): number => LM[`${side}${joint[0].toUpperCase()}${joint.slice(1)}` as keyof typeof LM];

export interface Point {
  x: number;
  y: number;
  visibility: number;
}

/** A frame is a flat [x, y, visibility] * 33, with x and y normalised to the picture. */
export function pointAt(frame: number[], landmark: number): Point {
  return { x: frame[landmark * 3], y: frame[landmark * 3 + 1], visibility: frame[landmark * 3 + 2] };
}

/** Left-side landmarks are odd and right-side are even, from the shoulders down. */
export function sideOf(landmark: number): Side | null {
  if (landmark < 11) return null;
  return landmark % 2 === 1 ? "left" : "right";
}

/**
 * Which pose frame belongs to a video time. The small tolerance absorbs rounding in the time the
 * browser reports for a presented frame, without ever moving to the next frame's picture.
 */
export function frameIndexAt(time: number, fps: number, frameCount: number): number {
  if (frameCount <= 0 || fps <= 0) return 0;
  return Math.min(frameCount - 1, Math.max(0, Math.floor(time * fps + 0.05)));
}

/** The time to seek to in order to show a frame: its middle, so the browser can't land on a neighbour. */
export const timeOfFrame = (index: number, fps: number): number => (index + 0.5) / fps;

export const frameOfMs = (ms: number, fps: number, frameCount: number): number => Math.min(frameCount - 1, Math.max(0, Math.round((ms / 1000) * fps)));

/** Which rep contains a moment, or null between reps. */
export function repAtMs(reps: { start_ms: number; end_ms: number }[], ms: number): number | null {
  const index = reps.findIndex((rep) => ms >= rep.start_ms && ms <= rep.end_ms);
  return index === -1 ? null : index;
}
