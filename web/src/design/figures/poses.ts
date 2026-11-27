/**
 * The general position of every library exercise, taken from its starting position and steps in
 * content/exercises.json. These identify an exercise at a glance. They are not form standards: the
 * form checks never compare anyone against them, and angles here are illustrative, not targets.
 *
 * Angles: 0 up, 90 forward (the figure faces right), 180 down, 270 back. Limbs are [near, far] side-on,
 * or [screen left, screen right] front-on. See skeleton.ts.
 */

import { type FigureSpec, arc, bench, box, cable, chair, dumbbell, plate, post, wall } from "./compose";
import type { LimbSpec, Pose } from "./skeleton";

const HANG: [LimbSpec, LimbSpec] = [[182, 180], [178, 180]];
const STAND: [LimbSpec, LimbSpec] = [[180, 180], [180, 180]];
const standing = (arms: [LimbSpec, LimbSpec] = HANG): Pose => ({ torso: 0, arms, legs: STAND });

// Squat bottom with heels down: thighs near horizontal, shins leaning forward, chest leaning to balance.
const SQUAT_LEGS: [LimbSpec, LimbSpec] = [[96, 208], [93, 206]];
const squatBottom = (arms: [LimbSpec, LimbSpec] = [[90, 90], [86, 86]], torso = 42): Pose => ({ torso, arms, legs: SQUAT_LEGS });

// Lunge bottom: front shin near vertical, back knee lowered toward the floor, torso upright.
const lungeBottom: Pose = { torso: 2, arms: HANG, legs: [[96, 182], [196, 280, { foot: 168 }]] };

// Lying face up, head to the left.
const supine = (arms: [LimbSpec, LimbSpec], legs: [LimbSpec, LimbSpec]): Pose => ({ torso: 270, head: 272, arms, legs });

export const FIGURES: Record<string, FigureSpec> = {
  // ------------------------------------------------------------ squat pattern
  sit_to_stand: {
    // Seated near the front of the chair, leaning forward from the hips to stand.
    pose: { torso: 32, arms: [[150, 138], [146, 134]], legs: [[92, 182], [89, 180]] },
    props: (j, floor) => [chair(j.hip[0] - 1, j.hip[1] + 3.4, floor)],
    contacts: ["toe0", "ankle0"],
  },
  bodyweight_squat: {
    pose: squatBottom(),
    ghost: { pose: standing([[92, 92], [88, 88]]), align: "ankle0" },
    contacts: ["toe0", "ankle0"],
  },
  pause_squat: {
    // The same bottom position as the bodyweight squat, held still: no ghost, because nothing moves.
    pose: squatBottom(),
    contacts: ["toe0", "ankle0"],
    review: "Same position as the bodyweight squat; only the missing movement trace tells them apart.",
  },
  goblet_squat: {
    // A weight held close to the chest lets the chest stay more upright.
    pose: squatBottom([[164, 28], [160, 32]], 30),
    props: (j) => [dumbbell([j.wrist0[0] + 1.2, j.wrist0[1] - 0.6])],
    contacts: ["toe0", "ankle0"],
  },
  single_leg_box_squat: {
    // Standing leg bends to sit back toward the box; the other foot is held off the floor in front.
    pose: { torso: 36, arms: [[92, 92], [88, 88]], legs: [[102, 210], [86, 94]] },
    props: (j, floor) => [box(j.hip[0] - 12, j.hip[0] + 1.5, j.hip[1] + 3.6, floor)],
    contacts: ["toe0", "ankle0"],
  },
  barbell_back_squat: {
    // The bar rests across the upper back; hands hold it beside the shoulders.
    pose: squatBottom([[212, 338], [208, 334]], 40),
    props: (j) => [plate([j.shoulder0[0] - 3.4, j.shoulder0[1] - 1.6])],
    contacts: ["toe0", "ankle0"],
  },

  // ------------------------------------------------------------ hinge pattern
  glute_bridge: {
    // Shoulders down, hips lifted so shoulders, hips and knees form a line, feet flat.
    pose: { torso: 246, head: 262, arms: [[97, 93], [95, 91]], legs: [[66, 196], [64, 194]] },
    contacts: ["toe0", "head"],
  },
  bodyweight_hip_hinge: {
    // Hips back, chest tipped forward, knees soft, hands on hips (elbows point out, so the arms look short).
    pose: { torso: 58, arms: [[214, 252, { k: [0.8, 0.45] }], [210, 250, { k: [0.8, 0.45] }]], legs: [[166, 190], [163, 188]] },
    contacts: ["toe0", "ankle0"],
  },
  dumbbell_rdl: {
    pose: { torso: 72, arms: [[182, 180], [178, 178]], legs: [[167, 190], [164, 188]] },
    props: (j) => [dumbbell(j.wrist0), dumbbell(j.wrist1, false)],
    contacts: ["toe0", "ankle0"],
  },
  single_leg_rdl: {
    // Hinge on one leg while the free leg reaches back in line with the torso.
    pose: { torso: 80, arms: [[184, 180], [178, 178]], legs: [[174, 184], [262, 264, { foot: 172 }]] },
    contacts: ["toe0", "ankle0"],
  },
  barbell_rdl: {
    pose: { torso: 72, arms: [[182, 180], [178, 178]], legs: [[167, 190], [164, 188]] },
    props: (j) => [plate(j.wrist0)],
    contacts: ["toe0", "ankle0"],
  },

  // ------------------------------------------------------------ push pattern
  wall_pushup: {
    // Body straight and leaning to the wall, elbows bending to bring the chest in.
    pose: { torso: 26, arms: [[118, 64], [114, 60]], legs: [[206, 206], [206, 206]] },
    props: (j, floor) => [wall(j.wrist0[0] + 1.6, j.head[1] - 9, floor)],
    contacts: ["toe0"],
  },
  incline_pushup: {
    // Hands on a sturdy table or bench, body in one straight line.
    pose: { torso: 60, arms: [[196, 174], [192, 172]], legs: [[240, 240], [240, 240]] },
    props: (j, floor) => [box(j.wrist0[0] - 5, j.wrist0[0] + 6, j.wrist0[1] + 1.4, floor)],
    contacts: ["toe0"],
  },
  knee_pushup: {
    // Straight from head to knees, knees on the floor, lowering the chest.
    pose: { torso: 56, arms: [[222, 180], [218, 178]], legs: [[236, 272, { foot: 292 }], [236, 272, { foot: 292 }]] },
    contacts: ["knee0", "wrist0"],
  },
  dumbbell_floor_press: {
    // Lying with knees bent, weights pressed up over the chest.
    pose: supine([[2, 358], [358, 2]], [[38, 160], [34, 158]]),
    props: (j) => [dumbbell(j.wrist0), dumbbell(j.wrist1, false)],
    contacts: ["toe0", "hip"],
  },
  pushup: {
    // Straight from head to heels, chest lowering, elbows bending back.
    pose: { torso: 74, arms: [[214, 180], [210, 178]], legs: [[254, 254], [254, 254]] },
    contacts: ["toe0", "wrist0"],
  },
  decline_pushup: {
    // Feet on a low step, hands on the floor, body straight.
    pose: { torso: 98, arms: [[214, 180], [210, 178]], legs: [[278, 278], [278, 278]] },
    props: (j, floor) => [box(j.ankle0[0] - 6, j.ankle0[0] + 2.5, Math.max(j.toe0[1], j.ankle0[1]) + 1.4, floor)],
    contacts: ["wrist0"],
  },
  barbell_bench_press: {
    // Lying on a bench, feet flat on the floor, bar held over the chest.
    pose: supine([[2, 0], [358, 0]], [[100, 186], [96, 184]]),
    props: (j, floor) => [bench(j.neck[0] - 4, j.hip[0] + 5, j.hip[1] + 3.4, floor), plate([j.wrist0[0], j.wrist0[1] - 0.5])],
    contacts: ["toe0"],
  },

  // ------------------------------------------------------------ pull pattern
  standing_shoulder_squeeze: {
    // Elbows bent at the sides and drawn back; the faint arms show where they start.
    pose: standing([[216, 98], [212, 94]]),
    ghost: { pose: standing([[182, 96], [180, 94]]), align: "hip" },
    contacts: ["toe0"],
  },
  prone_y_raise: {
    // Face down, arms overhead and lifted slightly off the floor.
    pose: { torso: 90, head: 90, arms: [[80, 80], [82, 82]], legs: [[266, 268, { foot: 262 }], [266, 268, { foot: 262 }]] },
    contacts: ["hip", "toe0"],
  },
  reverse_snow_angel: {
    // Face down, arms hovering by the sides; the faint arms show the overhead end of the sweep.
    pose: { torso: 90, head: 90, arms: [[278, 276], [276, 274]], legs: [[266, 268, { foot: 262 }], [266, 268, { foot: 262 }]] },
    ghost: { pose: { torso: 90, head: 90, arms: [[82, 82], [84, 84]], legs: [[266, 268, { foot: 262 }], [266, 268, { foot: 262 }]] }, align: "hip" },
    contacts: ["hip", "toe0"],
  },
  band_row: {
    // Standing tall facing the anchor, elbows pulled back past the ribs.
    pose: standing([[208, 94], [204, 92]]),
    props: (j, floor) => {
      const anchor: [number, number] = [j.shoulder0[0] + 20, j.shoulder0[1] + 2];
      return [wall(anchor[0], j.head[1] - 6, floor), cable(j.wrist0, anchor)];
    },
    contacts: ["toe0"],
  },
  dumbbell_row: {
    // Hinged forward, far hand braced on a bench, near hand pulling the weight toward the hip.
    pose: { torso: 76, arms: [[236, 176], [178, 178]], legs: [[172, 186], [158, 182]] },
    props: (j, floor) => [bench(j.wrist1[0] - 6, j.wrist1[0] + 7, j.wrist1[1] + 1.4, floor), dumbbell(j.wrist0)],
    contacts: ["toe0", "ankle0"],
  },
  lat_pulldown: {
    // Seated with thighs under the pads, bar pulled down to the upper chest.
    pose: { torso: 352, arms: [[196, 10], [192, 6]], legs: [[88, 184], [86, 182]] },
    props: (j, floor) => [
      box(j.hip[0] - 6, j.hip[0] + 6, j.hip[1] + 3.6, floor),
      box(j.knee0[0] - 3, j.knee0[0] + 3, j.knee0[1] - 4, j.knee0[1] - 2.4),
      post([j.hip[0] - 9, j.head[1] - 9], floor, 0),
      { ...cable([j.hip[0] - 9, j.head[1] - 9], [j.wrist0[0], j.head[1] - 9]), style: "prop" },
      cable(j.wrist0, [j.wrist0[0], j.head[1] - 9]),
    ],
    contacts: ["toe0"],
  },
  inverted_row: {
    // Hanging under a bar at waist height, body straight, heels down.
    pose: { torso: 296, head: 290, arms: [[6, 4], [2, 0]], legs: [[116, 116, { foot: 28 }], [116, 116, { foot: 28 }]] },
    props: (j, floor) => [post(j.wrist0, floor, 1.6)],
    contacts: ["ankle0"],
  },

  // ------------------------------------------------------------ lunge pattern
  supported_split_squat: {
    // Long split stance, one hand on a support, lowering straight down.
    pose: { torso: 2, arms: [[150, 166], [182, 180]], legs: [[98, 182], [198, 280, { foot: 168 }]] },
    props: (j, floor) => [post(j.wrist0, floor)],
    contacts: ["toe0", "toe1"],
  },
  supported_step_back: {
    // A short step back onto the toes, knees only slightly bent, hand resting on a counter.
    pose: { torso: 0, arms: [[154, 150], [182, 180]], legs: [[200, 214, { foot: 150 }], [172, 186]] },
    props: (j, floor) => [post(j.wrist0, floor, 6)],
    contacts: ["toe0", "toe1"],
    review: "Close to the hip flexor stretch at icon size; the shorter step and counter are the difference.",
  },
  reverse_lunge: {
    // The faint figure stands over the front foot: the back foot stepped away from it.
    pose: lungeBottom,
    ghost: { pose: standing(), align: "ankle0" },
    contacts: ["toe0", "toe1"],
  },
  forward_lunge: {
    // The faint figure stands over the back foot: the front foot stepped away from it.
    pose: lungeBottom,
    ghost: { pose: standing(), align: ["toe0", "toe1"] },
    contacts: ["toe0", "toe1"],
  },

  // ------------------------------------------------------------ core pattern
  dead_bug: {
    // On the back: one arm reaching overhead and the opposite leg straightening, the others at 90°.
    pose: supine([[284, 280], [0, 0]], [[0, 90], [84, 84]]),
    contacts: ["hip", "head"],
  },
  knee_plank: {
    pose: { torso: 72, arms: [[180, 90], [178, 88]], legs: [[252, 278, { foot: 296 }], [252, 278, { foot: 296 }]] },
    contacts: ["knee0", "wrist0"],
  },
  plank: {
    // Forearms and toes, one straight line from shoulders to ankles.
    pose: { torso: 82, arms: [[180, 90], [178, 88]], legs: [[262, 262], [262, 262]] },
    contacts: ["toe0", "wrist0"],
  },
  side_plank: {
    // Seen from the front: propped on one forearm, legs stacked, hips lifted into a line.
    pose: { view: "front", torso: 76, arms: [[256, 256], [180, 90, { k: [1, 0.3] }]], legs: [[256, 256], [256, 256]] },
    contacts: ["toe1", "elbow1"],
  },

  // ------------------------------------------------------------ cardio
  marching_in_place: {
    pose: { torso: 0, arms: [[204, 186], [152, 118]], legs: [[92, 180], [180, 180]] },
    contacts: ["toe1"],
  },
  brisk_walk: {
    // Mid-stride: front heel landing, back foot pushing off, arms swinging opposite.
    pose: { torso: 4, arms: [[206, 190], [156, 128]], legs: [[160, 170, { foot: 62 }], [198, 222, { foot: 146 }]] },
    contacts: ["ankle0", "toe1"],
  },
  step_ups: {
    // One foot up on the step, the other still on the floor behind.
    pose: { torso: 8, arms: [[200, 184], [160, 132]], legs: [[124, 182], [194, 200, { foot: 146 }]] },
    props: (j, floor) => [box(j.ankle0[0] - 4, j.ankle0[0] + 8, Math.max(j.toe0[1], j.ankle0[1]) + 1.4, floor)],
    contacts: ["toe1"],
  },
  jumping_jacks: {
    // Seen from the front: feet apart and arms up; the faint figure is the start, feet together.
    pose: { view: "front", torso: 0, arms: [[318, 334], [42, 26]], legs: [[198, 192], [162, 168]] },
    ghost: { pose: { view: "front", torso: 0, arms: [[186, 182], [174, 178]], legs: [[182, 180], [178, 180]] } },
    contacts: ["toe0", "toe1"],
  },
  jump_squat: {
    // In the air reaching tall; the faint figure is the squat it jumps from.
    pose: { torso: 0, arms: [[24, 14], [18, 10]], legs: [[182, 180, { foot: 160 }], [178, 178, { foot: 156 }]] },
    lift: 5,
    ghost: { pose: squatBottom([[150, 160], [146, 156]], 40) },
  },

  // ------------------------------------------------------------ balance
  supported_single_leg_stance: {
    // Beside a support with one hand on it, the near foot lifted slightly.
    pose: { torso: 0, arms: [[154, 166], [182, 180]], legs: [[152, 196], [180, 180]] },
    props: (j, floor) => [post(j.wrist0, floor)],
    contacts: ["toe1"],
  },
  tandem_stance: {
    // Seen side-on: one foot directly in front of the other, heel to toe.
    pose: { torso: 0, arms: [[186, 182], [176, 178]], legs: [[171, 181], [189, 179]] },
    contacts: ["toe0", "toe1"],
    review: "Heel-to-toe feet are a small detail at icon size; it can read as plain standing.",
  },
  single_leg_stance: {
    // Standing tall with hands free, one foot lifted off the floor.
    pose: { torso: 0, arms: [[188, 182], [172, 176]], legs: [[140, 186], [180, 180]] },
    contacts: ["toe1"],
  },

  // ------------------------------------------------------------ mobility and flexibility
  cat_cow: {
    // On hands and knees with the back rounded up; the faint figure is the opposite, chest lifted.
    pose: { torso: 74, arch: 3.2, head: 150, arms: [[170, 176], [168, 174]], legs: [[180, 270, { foot: 270 }], [178, 270, { foot: 270 }]] },
    ghost: { pose: { torso: 74, arch: -2.6, head: 60, arms: [[170, 176], [168, 174]], legs: [[180, 270, { foot: 270 }], [178, 270, { foot: 270 }]] }, align: "hip" },
    contacts: ["wrist0", "knee0"],
  },
  seated_trunk_rotation: {
    // Seen from the front, seated tall with arms crossed and the upper body turned; the arc shows the turn.
    pose: {
      view: "front", torso: 0, twist: 0.62,
      arms: [[172, 66, { k: [0.9, 1] }], [188, 294, { k: [0.9, 1] }]],
      legs: [[178, 180, { k: [0.3, 1] }], [182, 180, { k: [0.3, 1] }]],
    },
    props: (j, floor) => [
      box(j.hip[0] - 9, j.hip[0] + 9, j.hip[1] + 4.6, floor),
      { ...arc([j.hip[0] - 11, j.shoulder0[1] + 1], [j.hip[0], j.shoulder0[1] + 13], [j.hip[0] + 11, j.shoulder1[1] + 1]), front: true },
    ],
    contacts: ["toe0", "toe1"],
    review: "A turn cannot be drawn side-on or front-on alone, so the arc carries the movement.",
  },
  hamstring_stretch: {
    // Seated at the chair's edge, one leg straight with the heel down, leaning forward from the hips.
    pose: { torso: 42, arms: [[142, 122], [138, 118]], legs: [[118, 122, { foot: 32 }], [90, 182]] },
    props: (j, floor) => [chair(j.hip[0] - 1, j.hip[1] + 3.4, floor)],
    contacts: ["ankle0", "toe1"],
  },
  hip_flexor_stretch: {
    // Split stance holding a support, front knee bent, back leg long, hips shifted forward.
    pose: { torso: 356, arms: [[160, 150], [182, 180]], legs: [[212, 212, { foot: 150 }], [146, 182]] },
    props: (j, floor) => [post(j.wrist0, floor)],
    contacts: ["toe0", "toe1"],
    review: "Close to the supported step-back at icon size; the long straight back leg is the difference.",
  },
  chest_stretch: {
    // In a doorway, forearm upright against the frame behind, stepping gently forward.
    pose: { torso: 6, arms: [[268, 0], [182, 180]], legs: [[166, 184], [194, 182]] },
    props: (j, floor) => [wall(j.elbow0[0] - 1.8, j.head[1] - 7, floor)],
    contacts: ["toe0", "toe1"],
  },
};
