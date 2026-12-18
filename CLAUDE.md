# FORMVISION AI

AI-powered personalised fitness trainer with form correction and motion analysis.
Societal Based Mini Project (24CSE57), Semester V, New Horizon College of Engineering.
Sole developer: Bhuvan Tej. Guide: Dr Srividya G. **Hard deadline: 25 Nov 2026.**

## Current status

- **Stage 1, Flask API and React frontend built.** Done: computer vision engine, exercise library, plan generator, SQLite store, workout log, progress, progression, Streamlit test interface, evaluation tool, filming guide, the HTTP API with background analysis jobs, and the full React app served by Flask.
- **Live check built, on webcam and phone** (`formvision/engine/live.py`, `api/live.py`, `LivePage.tsx`): the same engine judges the set as it happens, and no video is recorded. On a phone it opens the back camera, can switch to the front, and fills the screen during a set. Tested with a sample squat clip played as the camera, also at phone size over HTTPS. Opened on one real iPhone over Wi-Fi; its accuracy there has not been measured.
- **Next:** tune and validate on the developer's clips (`eval/FILMING_GUIDE.md`, then `scripts/evaluate_clips.py`). Then user testing (SUS), a real phone over `--lan`, and the report. Streamlit stays until the developer approves removing it.
- **Validated on real footage:** rep counts for squat and push-up from the side. Refusals of wrong-exercise, group and edited clips. Plank on five Pexels side and oblique clips (no false alarms on good form; up-down plank refused; oblique gives no good-form time), but none of them shows a real fault. In Edge, the skeleton matches the frame the browser actually presents.
- **Not validated yet:** whether any check catches real form faults, front-view checks, lunge on clean footage, a real phone (only emulated so far), and real users. Most of this needs the filmed clips.
- All thresholds in `content/rules/` are provisional until tuned on labelled clips. Library text and `content/plan_rules.json` are unreviewed: they need checking by the guide or a qualified trainer.

Update this section at each milestone. Keep this file short.

## Settled decisions

Do not reopen these or re-analyse the deadline, team size or feasibility.

- **Two-stage frontend.** Stage 1: Streamlit as a temporary test interface; do not polish it. Stage 2: React + TypeScript + Vite + Tailwind (custom design system) + Flask API, replacing Streamlit once the core is stable.
- **Core independence.** `formvision/` must never import Streamlit, Flask or any UI code. The React app reuses the same core without rewriting it. All business logic stays in Python.
- **Stack.** Python, MediaPipe Pose Landmarker (Tasks API, `full` model by default), OpenCV, PyAV, NumPy, SciPy, Pydantic, SQLite. JSON for curated content. In Stage 2: TanStack Query, React Router, custom SVG charts with `d3-scale` and `d3-shape`, `motion`, Waitress, `cryptography` (only to make the `--lan` certificate). TypeScript stays on 5.9.3, because `openapi-typescript` breaks on 7.
- **Exercises with form analysis:** squat, push-up, plank, lunge. Hinge and row are library-only. Validate each one rather than assuming.
- **Design skills:** `frontend-design`, `design-first-ui-prompting`, `animation-systems`, `workflow-score-to-target`.

### Pending, ask only if it blocks work

Guide's rubric and report format, college rule on AI-assisted code, the meaning of "veteran" (default: experienced long-term trainee), age bands (default: 13-17, 18-29, 30-59, 60+; under-13s unsupported).

## Synopsis requirements

The official synopsis is the source of truth and overrides this summary. Do not invent requirements.

**Outcomes:** (1) possible form errors from images and videos; (2) landmarks, joint angles, alignment; (3) motion analysis across frames; (4) range of motion and rep counts for supported exercises; (5) visual feedback and corrections; (6) personalised suggestions and starter plan; (7) exercise library; (8) progress tracking and progression suggestions; (9) improved technique awareness and access.

**Profile inputs:** age group, level (beginner, intermediate, advanced, veteran), goal (general fitness, strength, weight management, flexibility, mobility), equipment (none, home, gym), weekly time, self-reported limitations.

**Plan:** rule-based; exercises with sets, reps, rest and weekly schedule; difficulty adjusts with progress.

**Library:** strength, cardio and conditioning, flexibility and mobility, balance. Each entry has target muscles, starting position, steps, breathing, common mistakes, safety tips, easier and harder variations. Includes warm-up and cool-down routines.

**Age and level guidance:** teens: bodyweight, technique first, light loads, supervised. Adults: balanced strength, cardio, mobility, progressive overload. Seniors: low-impact, balance, mobility, gentle strength, slower progression. Beginners: basic variations, short sessions. Intermediate and advanced: harder variations. Veterans: advanced progressions, form and joint-friendly training.

**Required notice:** general guidance only, not a substitute for a trainer or doctor. People with health concerns and older adults starting out should consult a doctor. Minors exercise under adult supervision.

**Hardware:** standard laptop, 8 GB RAM minimum, no dedicated GPU required.

## Architecture

```
formvision/
  schemas.py        Versioned AnalysisResult: the contract between the engine and any interface
  cli.py            Analyse a clip or photo from the command line
  engine/
    media.py        Standard upright H.264 copy; analysed AND played, so timestamps match
    pose.py         PoseBackend interface and MediaPipe backend; pose cached per file and model
    signals.py      Left/right swap repair, gap filling, smoothing
    geometry.py view.py reps.py rules.py render.py
    pipeline.py     analyse_video, analyse_photo, and all quality gates
    exercises/      One module per exercise; base.py holds the contract
  trainer/
    models.py       Profile, Exercise, Plan, WorkoutLog, Recommendation
    library.py      Loads and validates curated content
    planner.py      generate_plan; is_exercise_allowed is the hard safety filter
    progress.py     Summaries computed only from logged data
    progression.py  Suggestions from logs and saved form checks; never applied automatically
  store/db.py       SQLite. Videos are never stored. Deleting a profile removes all its data
  evaluation.py     Scores the engine against eval/manifest.json
content/            exercises.json, plan_rules.json, rules/<exercise>.json (_common.json is shared)
eval/               manifest.json (labelled clips), FILMING_GUIDE.md (generated from it), results/ (saved runs with threshold evidence)
ui/streamlit_app.py Temporary test interface
api/
  app.py            create_app factory; backend and paths are injectable for tests
  docs.py           route() validates input, wraps output and documents itself; builds OpenAPI
  errors.py         One error shape: {"error": {"code", "message", "details"}}
  lan.py            HTTPS gateway for `--lan`, because phones only open the camera on a secure page. Waitress stays on localhost
  jobs.py           One background worker. Owns temporary media and its deletion
  schemas.py        HTTP-only shapes. Core models are reused directly
  routes/           system, library, profiles, training, analysis. Thin, with no business logic
web/
  design/           DESIGN.md (the visual system), SCREENS.md (screen specs), SCORECARD.md (latest design review)
  openapi.json      Exported by scripts/export_openapi.py; a test fails if it drifts from the code
  src/api/          Generated schema.d.ts (never hand-edit), client, hooks, upload
  src/design/       Motion field, glyphs, exercise figures (figures/), status marks, week strip, hero, states
  src/features/     One folder per area. results/replay/ holds the synced stage, overlay and timeline
  e2e/              Playwright against the real API and pose model: journey, live, sync, honest-states, review
scripts/            Downloads, Phase 0 check, review_clip.py, evaluate_clips.py, export_openapi.py, export_motion_assets.py
tests/              test_engine_logic, test_engine_footage, test_trainer, test_store, test_evaluation, test_streamlit_page, test_api, test_api_integration
```

**API conventions:** base path `/api/v1`, documented at `/api/v1/openapi.json` (generate React types from this). Success is `{"data": ...}`, with `meta` on paged lists. Poll `GET /analysis/jobs/{id}` for progress. A clip the app cannot judge is a *completed* job with `analysis_status` saying so, while `failed` means the file could not be processed.

**Uploaded media is temporary:** the original is deleted when analysis ends. The standard copy exists only for replay and is deleted on job expiry (1 hour), on `DELETE`, and at server stop or start. Only measurements reach SQLite.

**To add an exercise:** write `engine/exercises/<id>.py`, add `content/rules/<id>.json`, register it in `exercises/__init__.py`. The pipeline does not change.

**Replay sync:** the overlay is driven by `requestVideoFrameCallback`'s `mediaTime`, outside React. Each upload becomes one H.264 copy that is both analysed and played, so frame numbers match by construction.

**Setup:** `python -m venv .venv`, `pip install -e ".[ui,api,dev]"`, `python scripts/download_models.py`, then in `web/`: `npm ci`, `npm run build`. Run with `python -m api` (serves the built app; `--lan` also prints an https address for a phone on the same Wi-Fi, with a self-made certificate in `data/tls/` that the phone warns about once), or `npm run dev` in `web/` beside it for development. Also `streamlit run ui/streamlit_app.py` and `formvision clip.mp4 --exercise squat`. After changing an API shape: `python scripts/export_openapi.py`, then `npm run gen:api`.

## Coding conventions

- Prefer the simplest solution that meets the requirement. Add a dependency only with a stated reason, and pin exact versions.
- Use MediaPipe's Tasks API. `mp.solutions` no longer exists in current releases.
- Pass frames to MediaPipe through `_to_mp_image`, because padded rows otherwise give a garbled image and silently detect nobody.
- Thresholds and feedback text live in `content/`, never in code. Each check declares its camera views and minimum confidence.
- Fix root causes. Never weaken a test or a threshold just to make it pass.
- Stage 2: TypeScript strict mode, no `any`, generated API types never hand-edited, design tokens instead of raw colours.
- Never commit videos, uploads, models, the database or `node_modules`. Commit only when asked.

## Computer vision limits

- **Never fake analysis, accuracy, metrics or results.** "Couldn't assess" is a valid and required result.
- One camera cannot judge depth reliably. Each check runs only from its supported view. An in-between angle still gives reps and tempo, but no joint-angle checks.
- **Not measurable:** lower-back rounding (no spine landmarks), bracing, muscle activation, shoulder-blade movement, weight distribution, load.
- Published MediaPipe angle errors are around 6° and can reach about 17° (secondary sources; check before citing). Keep the Borderline band wider than the error measured on real clips.
- Left/right swaps and occlusion of the far limb happen in side views. Equipment such as kettlebells can disturb landmarks.
- An all-clear means "no issues among the checks possible from this angle", never "perfect form".
- Accuracy is validated only on the people tested. Say so in the report. "All ages" applies to guidance, not detection accuracy.

## Testing and quality

- Frontend, in `web/`: `npx tsc --noEmit`, `npx vitest run`, and `npx playwright test` at checkpoints. It builds nothing itself, so run `npx vite build` first. It uses installed Edge, because Playwright's Chromium can't play H.264, and takes about 13 minutes.
- Run `pytest tests/test_engine_logic.py` for logic changes, and the footage tests only at checkpoints, since they take over a minute. Rep counts in footage tests must be confirmed by eye first. `scripts/review_clip.py` makes the images for this.
- Synthetic tests prove logic, not the pose model's accuracy. Do not report them as accuracy.
- **Plan safety tests must always pass:** a flagged limitation never gets an exercise tagged against it; seniors get no high-impact moves; teens get no heavy loads and always see the supervision notice; warm-up and cool-down are always present; jumping stays short and only on non-strength days. They run across about 15,000 profile combinations.
- **Also read sample plans after changing planner rules.** Rule tests only catch what they were written for: reading plans is how 15 minutes of continuous jump squats was caught.
- Never fake progress: with no logged data, summaries stay empty and progression says it needs more data.
- **Evaluation:** film labelled clips, tune on some, and test on others never used for tuning. Report clip counts. Provisional targets: rep count 90% within ±1; each check precision ≥ 0.80 and recall ≥ 0.70; speed ≤ 2× clip length on CPU; SUS ≥ 68; angle error measured against Kinovea. **Remove or demote checks that fail.**

## UI and UX (Stage 2)

- A premium fitness-tech product, not a generic admin dashboard. Derive the look from the subject (joints, angles, movement). Avoid near-black with neon accents, identical rounded cards, gradient washes, all-caps eyebrows and decorative 01/02/03 markers.
- **The visual system is "the motion plate": read `web/design/DESIGN.md` before changing the UI.** Colour appears only for the four finding states, each with its own shape, and hatching always means no data.
- Spend boldness on the results "form replay": video, skeleton overlay on canvas, angle readout and rep timeline in sync. `AnalysisResult.pose_track` already supplies the overlay data.
- The app serves seniors too: comfortable type size, strong contrast, large targets. Usable at phone width, visible keyboard focus, AA contrast, reduced motion respected.
- Design loading, empty, error and "couldn't assess" states. Works offline: no CDN fonts or scripts.
- Show only real data. No photos or AI-generated exercise images. Exercise figures are line drawings from one shared skeleton (`web/src/design/figures/`), labelled as a general position, not a form standard; poses flagged `review` need a trainer. Say "possible issue", never a diagnosis.

**Design skills, used sparingly:** `frontend-design` for direction; `animation-systems` for motion tokens; `design-first-ui-prompting` only for major screens; `workflow-score-to-target` for controlled review rounds, recording results in `web/design/SCORECARD.md`. `frontend-design` decides whether something moves; `animation-systems` supplies how. Meng To's three skills are installed unchanged in `.claude/skills/`, with the MIT licence and source commit beside them. They deliberately omit `disable-model-invocation`, so they can be used during the work, as the developer asked.

## Efficient workflow

The Claude Pro allowance is limited. Do not sacrifice quality, but avoid unnecessary work.

- Act as primary developer and make reasonable decisions independently. Ask only when a decision genuinely needs the developer.
- Group related changes into one task. Read only relevant files and do not re-read unchanged ones.
- Run tests at meaningful checkpoints. Do not re-run passing tests without a relevant change.
- No speculative refactors, duplicate implementations, extra documentation or unrequested subagents.
- Keep progress reports short: completed work, test results, blockers. Never claim something works without testing it.
- Record lasting decisions here, not in new files.
