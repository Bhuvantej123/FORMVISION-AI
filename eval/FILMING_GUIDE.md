# Filming guide for computer vision validation

Generated from `eval/manifest.json` by `scripts/evaluate_clips.py --write-guide`. Save files in `data/samples/own/` with exactly these names.

## Setup for every clip

- **One steady shot:** phone on a tripod or propped up. No zooming, moving or cuts.
- **Whole body in frame** for the whole clip, including feet and hands, with spare room around you.
- **Only you in frame.** Plain background, good light, and fitted clothes in a colour that contrasts with the wall.
- **Side view:** camera directly at your side, at hip height (floor height for push-ups and planks), 2 to 3 m away.
- **Front view:** camera straight in front of you, at hip height, 3 m away.
- **Landscape or portrait** are both fine. Keep your own count of reps if you do a different number from the table.

## Safety when filming faults

Bodyweight only. Exaggerate each fault gently, keep to the listed reps, and skip any clip that causes pain. The faults only need to be visible, not extreme.

## Takes

Film **take 1** of every clip for tuning. Film **take 2** on a different day or in different clothes. It is held out for testing and never used for tuning. A second person for take 2 would make the results stronger.

**Priority 1** is the minimum set, and **Priority 2** completes coverage.

## Video clips

| Pri | Filename (take 1, then _2) | Camera | Variation | Reps or time | How to perform it | Expected observable issue | Check it should flag |
|---|---|---|---|---|---|---|---|
| 1 | `lunge_front_good_1.mp4` | front | Reverse lunge, same leg each rep | 6 reps | Front knee over the second toe, hips level. | No fault | None |
| 1 | `lunge_front_knee_drift_1.mp4` | front | Reverse lunge, knee drifting | 6 reps | Let your front knee drift gently inward at the bottom. Keep it shallow and pain-free. | Front knee moves sideways off the line from hip to ankle | `lunge_knee_tracking` |
| 1 | `lunge_side_forward_lean_1.mp4` | side | Reverse lunge, torso folded | 6 reps | Lean your chest forward over the front thigh at the bottom. | Torso tilted well forward at the bottom | `lunge_torso` |
| 1 | `lunge_side_good_1.mp4` | side | Reverse lunge, same leg each rep | 6 reps | Back knee close to the floor, torso upright, front heel down, stand fully. | No fault | None |
| 1 | `lunge_side_shallow_1.mp4` | side | Reverse lunge, partial | 6 reps | Step back but lower only a little, with the front knee well above 90°. | Front knee angle stays large at the bottom | `lunge_depth` |
| 1 | `plank_side_good_forearm_1.mp4` | side | Forearm plank | 20 s | Elbows under shoulders, straight line from shoulders to ankles. | No fault | None |
| 1 | `plank_side_hips_high_1.mp4` | side | Forearm plank, hips raised | 15 s | Raise your hips into a shallow upside-down V. | Hips clearly above a straight body line | `plank_hip_pike` |
| 1 | `plank_side_hips_sag_1.mp4` | side | Forearm plank, hips dropped | 15 s | Let your hips drop below the line. Stop if your back complains. | Hips clearly below a straight body line | `plank_hip_sag` |
| 1 | `pushup_side_good_1.mp4` | side | Floor push-up, hands on the floor | 6 reps | Straight body line, chest near the floor, arms straight at the top. | No fault | None |
| 1 | `pushup_side_hips_high_1.mp4` | side | Floor push-up, hips raised | 6 reps | Raise your hips into a shallow upside-down V. | Hips clearly above a straight body line | `pushup_hip_pike` |
| 1 | `pushup_side_hips_sag_1.mp4` | side | Floor push-up, hips dropped | 6 reps | Let your hips drop below the shoulder-to-ankle line. Keep to a few reps and stop if your back complains. | Hips clearly below a straight body line | `pushup_hip_sag` |
| 1 | `pushup_side_shallow_1.mp4` | side | Floor push-up, partial | 6 reps | Bend your elbows only slightly, keeping your body straight. | Elbows stay wide open at the bottom | `pushup_depth` |
| 1 | `squat_front_good_1.mp4` | front | Bodyweight squat | 8 reps | Knees stay in line with your toes, weight even on both feet. | No fault | None |
| 1 | `squat_front_knees_in_1.mp4` | front | Bodyweight squat, knees caving | 8 reps | Let both knees drift gently inward at the bottom. Keep it shallow and pain-free. | Gap between the knees is narrower than the gap between the ankles | `squat_knee_tracking` |
| 1 | `squat_side_forward_lean_1.mp4` | side | Bodyweight squat, chest dropped | 8 reps | Let your chest fold toward your knees at the bottom. Keep it light and within comfort. | Torso much closer to horizontal than vertical at the bottom | `squat_torso` |
| 1 | `squat_side_good_1.mp4` | side | Bodyweight squat, hands forward | 8 reps | Thighs at least parallel to the floor, heels down, chest up, stand fully each rep. | No fault | None |
| 1 | `squat_side_heels_lift_1.mp4` | side | Bodyweight squat, on the toes | 8 reps | Let both heels rise clearly off the floor as you lower. Wear shoes or socks that contrast with the floor. | Heels visibly leave the floor | `squat_heels` |
| 1 | `squat_side_shallow_1.mp4` | side | Bodyweight squat, quarter depth | 8 reps | Stop with thighs well above parallel, about a quarter of the way down. | Knee angle stays large at the bottom | `squat_depth` |
| 2 | `lunge_front_pelvis_tilt_1.mp4` | front | Reverse lunge, hip dropped | 6 reps | Let one hip drop clearly lower than the other at the bottom. | Hip line tilts at the bottom | `lunge_pelvis` |
| 2 | `lunge_side_rear_straight_1.mp4` | side | Lunge, back leg nearly straight | 6 reps | Bend the front knee and keep the back leg almost straight. | Back knee stays nearly straight at the bottom | `lunge_rear_knee` |
| 2 | `lunge_side_short_stride_1.mp4` | side | Lunge, very short step | 6 reps | Take a short step so your front knee travels well past your toes. Keep it gentle. | Front shin tilted well forward at the bottom | `lunge_front_shin` |
| 2 | `plank_side_good_straight_1.mp4` | side | Straight-arm plank | 20 s | Hands under shoulders, straight line from shoulders to ankles. | No fault | None |
| 2 | `plank_side_shoulders_off_1.mp4` | side | Forearm plank, elbows too far forward | 15 s | Place your elbows well in front of your shoulders. | Shoulders sit clearly behind the elbows | `plank_shoulder_stack` |
| 2 | `pushup_front_good_1.mp4` | front | Floor push-up, camera on the floor facing your head | 6 reps | Both arms bend evenly. | No fault | None |
| 2 | `pushup_front_uneven_1.mp4` | front | Floor push-up, one arm lagging | 6 reps | Lower more on one side than the other, gently. | One elbow bends clearly more than the other | `pushup_symmetry` |
| 2 | `pushup_side_no_lockout_1.mp4` | side | Floor push-up, never straightening | 6 reps | Press up only until your elbows are about 120°, then lower again. | Elbows stay bent at the top | `pushup_lockout` |
| 2 | `squat_front_hip_shift_1.mp4` | front | Bodyweight squat, shifted | 8 reps | Shift your hips clearly toward one foot as you lower. | Hips move sideways over one foot at the bottom | `squat_hip_shift` |
| 2 | `squat_side_no_lockout_1.mp4` | side | Bodyweight squat, never standing tall | 8 reps | Full depth at the bottom, but stop rising with your knees still clearly bent. | Knees stay bent at the top | `squat_lockout` |
| 2 | `squat_side_uneven_depth_1.mp4` | side | Bodyweight squat, mixed depth | 8 reps | Alternate one deep rep and one quarter rep. | Depth varies clearly between reps | `depth_consistency` |
| 2 | `squat_side_uneven_tempo_1.mp4` | side | Bodyweight squat, mixed speed | 8 reps | Alternate one fast rep (1 second) and one slow rep (5 seconds). | Rep duration varies clearly | `tempo_consistency` |

## Refusal clips (one take each)

These prove the app says it cannot assess a clip rather than guessing.

| Pri | Filename | Camera | Selected exercise | How to perform it | Expected result |
|---|---|---|---|---|---|
| 1 | Reuses `squat_side_good_1.mp4` | Side | pushup | No new filming. Reuses the good squat clip, with Push-up selected. | `unsupported_movement`. Says this does not match a push-up. |
| 1 | `refuse_squat_feet_cropped.mp4` | Side, framed so your feet are out of shot | squat | Normal squats. | `could_not_assess`. Says the knees and ankles were not clearly visible. |
| 1 | `refuse_squat_oblique.mp4` | About 45° between front and side | squat | Normal squats. | `ok`. Reps are counted, but joint-angle checks report that they could not be assessed. |
| 2 | `refuse_no_reps.mp4` | Side | squat | Stand still for 10 seconds. | `could_not_assess`. Says no repetitions were found. |
| 2 | `refuse_squat_handheld_zoom.mp4` | Side, walking toward you or zooming during the clip | squat | Normal squats. | `could_not_assess`. Says the camera moved, zoomed or cut. |
| 2 | `refuse_squat_two_people.mp4` | Side, with a second person fully in frame | squat | Normal squats. The other person can stand still. | `could_not_assess`. Says more than one person is in frame. |

## Photos

| Pri | Filename | Camera | How to perform it | Phase it should detect | Check it should flag |
|---|---|---|---|---|---|
| 1 | `photo_plank_side_good.jpg` | side | Hold a forearm plank with a straight body line. | hold | None |
| 1 | `photo_plank_side_sag.jpg` | side | Hold a forearm plank with your hips dropped. | hold | `plank_hip_sag` |
| 1 | `photo_pushup_side_bottom.jpg` | side | Hold the bottom of a push-up, or use a timer shot. | bottom | None |
| 1 | `photo_squat_side_bottom_good.jpg` | side | Hold the bottom of a deep squat. | bottom | None |
| 1 | `photo_squat_side_bottom_lean.jpg` | side | Hold the bottom of a squat with your chest folded forward. | bottom | `squat_torso` |
| 2 | `photo_lunge_side_bottom.jpg` | side | Hold the bottom of a lunge, torso upright. | bottom | None |
| 2 | `photo_squat_side_standing.jpg` | side | Stand tall. | top | None |

**Priority 1 total:** 20 video clips for take 1, plus 18 repeats for take 2, and 5 photos.
