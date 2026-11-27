# FORMVISION visual identity

Tokens in `src/styles/tokens.css` are the source of truth. This file records why.

## Subject

A phone camera turns a moving body into lines and tells you, honestly, what those lines say.
The audience runs from supervised teenagers to senior citizens, so legibility is part of the identity.

## Concept: the motion plate

In the 1880s Étienne-Jules Marey photographed moving people on one plate, turning movement into
strobed lines. That is the origin of motion capture and it is exactly what this product does. Everything
visual comes from that idea: one plate, many moments, time as distance.

The memorable thing is the **frieze**: real human motion drawn as strobed skeletons stepping across the
page. In the app's backgrounds it is sample motion. On the results screen it is **your own rep**.

## Colour: a two-colour print

The whole app is printed in two colours, like a cyanotype. Dark mode is the negative and light mode is the
positive: ink and ground simply swap.

| Name | Dark (negative) | Light (positive) | Role |
|---|---|---|---|
| Ground | `#0A1C5E` | `#E8EDFA` | The page |
| Plate | `#10277A` | `#F8FAFF` | Sheets that slide over the page |
| Ink | `#F5F7FF` | `#0A1C5E` | Text, lines, primary buttons |
| Theatre | `#050F3A` | same | The dark room around video, in both modes |

**Colour means something, or it isn't there.** The only hues besides blue and white are the four finding
states. When coral appears it means "look here".

| State | Shape | Dark | Light |
|---|---|---|---|
| Good | Full disc | `#5FE3C0` | `#00724F` |
| Borderline | Half disc | `#FFD666` | `#A97B00` |
| Possible issue | Diamond | `#FF8A75` | `#C4321B` |
| Couldn't assess | Hatched square | `#A9B8EC` | `#56659C` |

Every state has its own shape, so colour is never the only signal. **Hatching always means "no data".**

## Type

- **Archivo** (variable width and weight): headlines and numbers. Width carries the hierarchy, in the spirit of a
  muscle under load: the bigger the type, the more compressed (62%). Small titles relax to full width.
- **Atkinson Hyperlegible Next**: all reading text. Designed by the Braille Institute for low vision, chosen
  because this app serves older adults. Base size is 18px.
- Sentence case everywhere. Numbers are tabular. Lines stay under 65 characters or so.

## Layout

- Left-aligned, poster-scale type on an open field, with the frieze behind it.
- No sidebar and no grid of stat tiles. Screens read as a sentence first, with data under it.
- **Sheets**: content slides up over a sticky hero as you scroll, which gives real depth with no scroll effects.
- **Exposure strips**: tall narrow frames are the one recurring device. They only ever show real sequences: days of the
  week, reps, checks, weeks of history.
- Radii carry hierarchy: sheets 36px, stage 24px, inputs 16px, frames 6px, buttons fully round.
- A text-only dock at the bottom on every screen size. Its blur only works with `view-transition-name` on the blurred element itself: on a parent, that name creates a backdrop root and the blur sees nothing.
- On phones the figure stands on its own floor above the headline, so the floor line never crosses type.
- On short laptops (the `short:` variant, under 760px tall) crowded heroes rearrange instead of being cut off, and the replay tightens so the video, controls and timeline share one screen.
- Small text links and disclosures use `.tap` and `.tap-row`: 44px targets that don't move anything around them.

## Motion tokens (from animation-systems)

| Token | Value | Use |
|---|---|---|
| `--dur-micro` | 140ms | Hover, press |
| `--dur-state` | 220ms | Toggles, selection |
| `--dur-small` | 280ms | Popovers, toasts, route changes |
| `--dur-section` | 560ms | Sheets, steps |
| `--dur-hero` | 1200ms | The one headline moment per page |
| `--ease-out` | `cubic-bezier(.16,1,.3,1)` | Entering, UI |
| `--ease-emph` | `cubic-bezier(.2,.9,.1,1)` | Emphasis |
| `--ease-in` | `cubic-bezier(.4,0,1,1)` | Exiting |

Offsets 8, 16 and 24px. Stagger 60ms, or 40ms on phones. No bounce.

**Where motion is allowed** (`frontend-design` decides whether, `animation-systems` decides how):
1. **The frieze:** the one piece of ambient motion. It pauses offscreen and in hidden tabs, and becomes a still plate under reduced motion.
2. **Strobe-in:** a page's headline arrives once as ghost exposures that converge. The one orchestrated moment.
3. **Answers to actions:** selection wipes, the dock pill, sheets, the theme flip, shared-element route changes, and the session swap when you choose a day. The week bars on Progress are exposed from the floor up once on arrival, because that chart is the page's opening statement.
4. **The replay:** everything that moves there is your data.

Cards don't lift on hover and sections don't fade in on scroll. Those read as generated.

## Plan review (first pass, then what changed and why)

- **Single warm accent on deep blue: changed.** A safelight amber on everything still read as "dark theme plus one accent".
  Removing the accent made colour meaningful, which fits an honest feedback product better.
- **Near-black ground: rejected.** That is the default for fitness tech. A saturated blue ground is unmistakable.
- **Sidebar dashboard with stat tiles: rejected.** Numbers are the default hero. The sentence is the hero here.
- **Generated exercise illustrations: rejected.** They could show wrong form in a form-correction app.
- **Exercise figures: added later, on the developer's request (`feature/exercise-illustrations`).** Abstract pattern marks didn't say
  which exercise a row was. Each library exercise now has a line figure built from one shared skeleton (`src/design/figures/`):
  same proportions and strokes, ink on the ground, far limbs and props quieter, a faint ghost pose where the movement matters.
  Poses come from each entry's starting position and steps, not from its name. They identify an exercise and are not form
  standards: the exercise page says so, and no check compares anyone against them. Poses flagged `review` in `poses.ts` need a
  trainer's eye. The abstract marks remain as the fallback and as the library's section marks.
- **3D skeleton: rejected.** It would display depth values, the least reliable output of the pose model.

## Words

Plain verbs, sentence case, no filler. Never "perfect form": an all-clear means no issues among the checks this
angle allows. Say "possible issue", never a diagnosis. An action keeps its name through the flow: "Check my form" and "form check".

## Status colours and charts

Status colours were run through the `dataviz` validator on both sheets. Light passes all checks. Dark passes contrast, colour-blind
separation and the normal-vision floor. Its lightness-band check is scoped to categorical palettes, and these are states with their own shapes.
Status colours appear on marks only: text beside them stays in ink. Charts follow the same skill: thin marks, a surface gap between
segments, hover and keyboard tooltips, and a table view behind every chart.
