# Frontend design scorecard

Target: **8 out of 10 on every screen, and 9 for Results and form replay**, the signature screen. Scores are never rounded up.

Date: 2026-11-08. Benchmark: Apple Fitness+ and WHOOP for polish and data clarity. Judged by: self, the assistant that built it, with no independent judge, so these are judgements and not a usability result. SUS testing with real people is still to do.

Evidence: real captures against the real API and pose model, in `data/qa/frontend/` (kept out of Git because captures show video frames). Made by `web/e2e/journey.spec.ts`, `honest-states.spec.ts` and `review.spec.ts`.

## Rubric (0 to 2 points each, half points allowed, total out of 10)

| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| First read | Unclear what the screen is for | Clear, but elements compete for attention | Purpose and next action read at a glance, with one main action |
| Identity and craft | Could be any template | Recognisable, with visible alignment, spacing or legibility flaws | Unmistakably the motion plate, with rigorous alignment and nothing colliding |
| Motion and depth | None, or janky | Present but decorative or in the way | Answers actions or shows real motion, holds frame rate, correct under reduced motion |
| Honest states | Missing or misleading | Present but generic, or a dead end | Loading, empty, error and "couldn't assess" are designed and say what to do next. Real data only |
| Reach | Breaks at a size or fails AA | Works, with flaws at some sizes | 320 to 1920 wide, short laptops, both themes, AA contrast, large targets, keyboard |

Reach is held at 1.5 on every screen until the app has been used on a real phone. So far phones are emulated in Edge.

## Scores

| Screen | Before | First read | Identity | Motion | Honest | Reach | After | Main fault fixed |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Onboarding and setup | 8.5 | 2 | 2 | 2 | 1.5 | 1.5 | **9** | The figure now stands on its own floor above the headline on phones. Reading text clears the frieze. A long list of people no longer buries the figure |
| Today | 7.5 | 2 | 1.5 | 2 | 2 | 1.5 | **9** | Fits a short laptop and 320 px. Empty states lead to an action. Suggestion rows no longer squeezed |
| Plan and logging | 7 | 2 | 1.5 | 1.5 | 2 | 1.5 | **8.5** | Dock blur repaired. One left edge, with WHO guidance beside the session. 44 px targets. Choosing a day shows the change |
| Library and exercise | 7.5 | 2 | 1.5 | 1.5 | 2 | 1.5 | **8.5** | Dock blur repaired. Larger targets. "0 exercises. Bars show difficulty" removed |
| Check and analysis | 8 | 2 | 2 | 2 | 2 | 1.5 | **9.5** | The print takes the clip's own shape, so portrait clips aren't tiny. Failure says which files work, and no longer names a temporary file |
| Results and replay | 8.5 | 2 | 1.5 | 2 | 2 | 1.5 | **9** | Video, controls and timeline share one screen on a 1366x650 laptop. Refused clips show how to film. Saved checks use the full width |
| History | 7 | 1.5 | 1.5 | 1.5 | 2 | 1.5 | **8** | Rows say what was done, with a real bar for each set. Months form an index. Part of the same world as Progress. Rows open smoothly |
| Progress | 7 | 2 | 1.5 | 1.5 | 2 | 1.5 | **8.5** | Suggestions moved up beside the opening chart. Clear heading levels. Grammar fixed. Pain marked by shape, not coloured text |

Result: 8 of 8 at or above target. Average 7.56 to 8.75. 2 of 8 met their target before this round.

## Measured on the final build

| Check | Result |
|---|---|
| Frieze | Kept the display's rate (144 fps), 0 long tasks, worst gap 8 ms |
| Replay | Kept the display's rate (145 fps), 0 long tasks, worst gap 8 ms, 1 of 176 video frames dropped |
| Sync | Every decoded frame matched the frame mapping. Stepping moves exactly one frame |
| Portrait clip | Same shape from preview to replay. Skeleton canvas within 1 px of the video on both sizes |
| Sideways scrolling | None on 9 routes at 5 sizes, from 320x568 to 1920x1080 |
| Targets on phones | All at least 44 px at 390 wide, and at least 24 px (WCAG AA) at 320 wide |
| Short laptop, 1366x650 | Timeline on the first screen |
| Keyboard only | Dock, focus ring, replay keys, timeline and rep plates all work |
| Accessibility | Axe finds no serious problems in either theme. Contrast measured by a unit test |
| Reduced motion | The frieze is a still plate, and nothing plays by itself |

These numbers come from the development laptop in Edge. They are not from a minimum-spec laptop.

## Rounds

| Round | Changed | Lowest item after |
|---|---|---|
| Baseline | None | Plan, History and Progress, 7 |
| 1 | Dock root cause, targets, phone hero, short-laptop layout, Plan and History layouts, portrait preview, refused and saved screens | History, 7.5 |
| 2 (same rubric) | History row titles, smooth disclosures, short lists of people, last wording fixes | History, 8 |

## Known nits at the bar

- Results: 12 pill-shaped controls around the stage. Each earns its place, but together they are dense.
- History: rows look alike when someone repeats the same session, and it is the plainest screen.
- Today: the sheet below the hero is much quieter than the hero.
- At 320 px wide, the seven-day strip's targets are 34 px wide: past AA, but not large.
- On a short laptop the live angle row is hidden, because the same angles stay on the skeleton. Turning off Angles there leaves no angle readout, though the timeline still shows the series.
- On a phone, a portrait clip's preview pushes the "you can leave this page" text under the dock until you scroll.
- The portrait test uses real footage cropped to 9:16, not a file from a phone.
