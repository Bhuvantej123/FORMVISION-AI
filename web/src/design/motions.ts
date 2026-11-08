// Real human movement, extracted by scripts/export_motion_assets.py from freely licensed clips.
// Credits are in src/assets/motion/NOTICE.md. These are decoration, and are never anyone's results.
import type { Pattern } from "@/api/types";
import lunge from "@/assets/motion/lunge.json";
import plank from "@/assets/motion/plank.json";
import pushup from "@/assets/motion/pushup.json";
import squat from "@/assets/motion/squat.json";

export interface MotionAsset {
  fps: number;
  joints: string[];
  bones: [number, number][];
  /** One flat [x0, y0, x1, y1, ...] per frame. One unit is a standing height, with y up from the ground. */
  frames: number[][];
}

export type MotionName = "squat" | "pushup" | "plank" | "lunge";

export const MOTIONS: Record<MotionName, MotionAsset> = {
  squat: squat as unknown as MotionAsset,
  pushup: pushup as unknown as MotionAsset,
  plank: plank as unknown as MotionAsset,
  lunge: lunge as unknown as MotionAsset,
};

const PATTERN_MOTION: Partial<Record<Pattern, MotionName>> = {
  squat: "squat",
  hinge: "squat",
  push: "pushup",
  pull: "pushup",
  lunge: "lunge",
  core: "plank",
};

export const motionForPattern = (pattern: Pattern | undefined): MotionName => (pattern && PATTERN_MOTION[pattern]) || "squat";

export function isMotionName(value: string | null | undefined): value is MotionName {
  return value === "squat" || value === "pushup" || value === "plank" || value === "lunge";
}
