# Screen specs

Written with the `design-first-ui-prompting` template before each screen was built. The system in `DESIGN.md` is
locked, so each spec only states what is specific to that screen. Iterate one variable at a time.

## 1. Welcome and setup

- **Goal:** someone new understands the promise, gives their details and accepts the safety notice. Success: plan built in under two minutes with no help.
- **Format:** full viewport, one question per screen, 360px upward.
- **Layout:** type left, frieze right. Question as `display-l`, answers below as large rows that fill with ink when chosen. A real step strip at the top (this is a true sequence). Back and Continue at the bottom.
- **Hierarchy:** question, then answers, then one line of help.
- **Copy:** "Let's see how you move." / "Film a set with your phone. FORMVISION tracks your joints, counts your reps and tells you what to work on, along with anything it can't judge from that angle." / "Get started".
- **Steps:** name, age, experience, goal, equipment, time, limitations, safety.
- **Constraints:** form choices come from `GET /options`. The safety notice is the API's text, unedited.
- **Negative:** no account language, no marketing claims, no fake testimonials.

## 2. Today

- **Goal:** know what to do today in one glance. Personal, and honest when there is no data.
- **Layout:** sticky hero with the frieze of today's first movement. Headline is a sentence: day, session, minutes. Two actions. Week strip at the bottom of the hero. A sheet slides over with next steps, last form check and this week.
- **Hierarchy:** headline, then start action, then week strip, then sheet.
- **Copy:** "Thursday. Full body, about 38 minutes." / "Start this session" / "Check my form". Rest day: "Rest day. Next up is Friday." Empty: "Log a session or two and suggestions will appear here."
- **Negative:** no stat tiles, no streak invented from nothing, no greeting filler.

## 3. Plan and logging

- **Goal:** see the week, understand why each exercise is there, and log what was really done.
- **Layout:** week strip as tabs. Session reads as a real sequence: warm-up, exercises, cool-down. Each exercise row: glyph, name, dose, then why on demand. Safety notices and the WHO comparison in a sheet below.
- **Copy:** "Your week" / "3 sets of 8 to 12 reps" / "Log this workout" / "Workout logged".
- **Logging:** one exercise at a time on phones. Per-set amounts, how it felt, and an explicit pain question.
- **Constraints:** show `unfilled` and guideline gaps plainly. Offer a rebuild when `up_to_date` is false.

## 4. Library and exercise detail

- **Goal:** find an exercise and learn to do it safely.
- **Layout:** an index, not a card grid. Large names grouped by movement type with a motion glyph and difficulty frames. Search and filters above. Detail: huge name, then steps as a true numbered sequence, breathing, mistakes, safety, and an easier and harder ladder.
- **Copy:** "Exercises" / "Not suggested for your profile" / "Guidance only. Form checks aren't available for this exercise yet."
- **Negative:** no stock photos, no generated bodies.

## 5. Check my form, and analysis progress

- **Goal:** film correctly first time, upload, and trust what is happening while it runs.
- **Layout:** choose the exercise (the background frieze changes to match), see a camera set-up diagram, drop a file. Limits and what a camera can't see stay visible, not buried.
- **Progress:** the uploaded clip develops like a print: a blue wash clears from left to right, driven by the job's real progress. Stage name from the API. Say plainly that it's safe to leave.
- **Copy:** "Check your form" / "Check my form" / "Finding your body position" / "You can leave this page. The check keeps running."
- **Errors:** file type, size, full queue and failed jobs each say what happened and what to do next.

## 6. Results and form replay (signature)

- **Goal:** see your own movement and know the one or two things to work on, with limits stated.
- **Format:** an always-dark theatre for video in both themes. The lights go down when you arrive.
- **Layout, desktop:** stage (video, skeleton, joint arcs) left. Headline, findings and actions right. Rep timeline under the stage, full width. Below the theatre, a film strip of **your reps as real motion plates**, then checks that passed, checks that could not run, and limits.
- **Layout, phone:** stage first and sticky-free, then timeline, findings, reps.
- **Hierarchy:** the movement, then the headline count, then findings ranked by the backend.
- **Headline copy:** "6 reps. 1 thing to work on." / "6 reps. Nothing flagged from this angle." Never "perfect".
- **Sync:** the overlay and timeline are driven by the video's presented frame. Every number comes from the API.
- **Honest states:** hatching for no data. Low-confidence bones are dashed. No joint arcs unless filmed side-on. No range of motion from an in-between angle. A whole-clip refusal gets its own screen with guidance.
- **Limits block:** count confidence in plain words, share of frames tracked, camera view, provisional thresholds, what a camera can't see.

## 7. History

- **Goal:** find what was done and correct mistakes.
- **Layout:** one timeline of workouts and form checks, grouped by month, newest first. Rows expand to what was logged. Saved checks open without replay and say why: the video was deleted as promised.
- **Empty:** "Nothing logged yet."

## 8. Progress

- **Goal:** see real change, and never a made-up score.
- **Layout:** sentence headline from real counts. Week strip for the last 8 weeks against the plan. One small chart per exercise. Form checks grouped by exercise and camera view, never mixed.
- **Constraints:** one data point shows as a point with "log it again to see a trend". Uploads that couldn't be assessed are counted separately.
- **Negative:** no overall fitness score, no rings, no estimated calories.
