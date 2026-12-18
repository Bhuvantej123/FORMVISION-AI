"""Chapters 5, 6 and 7: implementation, testing, results and snapshots."""

from docbuilder import Report


def chapter5(r: Report):
    r.chapter(5, "Implementation")
    r.h2("5.1 Why Implementation Details Matter")
    r.p("The implementation phase turns the design into a working system. Recording its details matters because the quality of a computer vision system depends heavily on small decisions: how frames are fed to the model, how noisy signals are cleaned, which thresholds are used, and how results are kept in step with the video. This chapter explains how each part was built and shows the key code.")
    r.p("The project contains about 4,600 lines of Python (the engine 2,166, the trainer 821, the store 240 and the API 1,411) and about 8,000 lines of TypeScript in the web interface, not counting tests and generated code. The code is organised as follows:")
    r.code("""FORMVISION-AI/
|-- formvision/            Python core: never imports a user interface
|   |-- schemas.py         AnalysisResult and live-update models
|   |-- engine/            media, pose, signals, geometry, view, reps,
|   |   |                  rules, pipeline, live
|   |   `-- exercises/     base.py, squat.py, pushup.py, plank.py, lunge.py
|   |-- trainer/           models, library, planner, progress, progression
|   |-- store/db.py        SQLite storage
|   |-- evaluation.py      scoring against labelled clips
|   `-- cli.py             command-line analysis
|-- content/               exercises.json, plan_rules.json, rules/<exercise>.json
|-- api/                   Flask app, route decorator, job and live managers, routes/
|-- web/                   React + TypeScript interface (Vite, Tailwind)
|-- eval/                  manifest.json, FILMING_GUIDE.md, results/
|-- scripts/               model download, evaluation, OpenAPI export
`-- tests/                 pytest suites""")

    r.h2("5.2 System Environment Setup")
    r.p("The system is set up once on the laptop with a Python virtual environment and the Node.js package manager. The pose model files are downloaded by a script because they are not stored in the code repository, and the web interface is built into static files that the Flask server then serves from a single local address.")
    r.code("""python -m venv .venv
.venv\\Scripts\\Activate.ps1
pip install -e ".[ui,api,dev]"
python scripts/download_models.py
cd web; npm ci; npm run build; cd ..
python -m api            # opens on http://localhost:8000
python -m api --lan      # also reachable from a phone on the same Wi-Fi""")
    r.p("Exact package versions are pinned so that the system behaves the same on every machine. The code is kept in a private GitHub repository, with separate branches for larger features such as the exercise figures and live mode, so that the working version is never put at risk while a feature is being built.")

    r.h2("5.3 Frontend Implementation")
    r.p("The frontend is a React 19 application written in strict TypeScript, built with Vite and styled with Tailwind CSS through a custom design system called **the motion plate**. It is responsible for presenting results clearly; it contains no business logic. React Router loads each of the fifteen screens on demand, and TanStack Query manages server data, including polling a running analysis job every 0.6 seconds until it finishes.")
    r.p("The types of every request and response are generated from the API's OpenAPI description, so the interface cannot drift from the server. Colour is used only for the four finding states (good, borderline, possible issue and couldn't assess), each with its own shape, and hatching always means that no data exists. The design was reviewed in scored rounds and checked for keyboard use, phone widths from 320 pixels, and contrast in both light and dark themes.")
    r.p("The most important part of the frontend is the **synced form replay**. The results screen plays the person's video with a skeleton overlay, joint-angle readouts and a repetition timeline. To keep them in exact step without re-rendering React on every frame, a callback registered with the browser's `requestVideoFrameCallback` receives the media time of each frame the browser presents, maps it to the matching pose frame, and draws the skeleton on a canvas.")
    r.p("The **live check screen** opens the webcam, counts down for 10 seconds so the person can step back, then sends frames to the server. To keep the skeleton exactly on the body, it shows the very frame that was analysed with that frame's own skeleton, both drawn at the frame's real size (shortened):")
    r.code("""while (running.current && session.current === live) {
  const began = performance.now();
  fctx.drawImage(video, 0, 0, size.w, size.h);            // at most 640 px wide
  const blob = await new Promise((resolve) =>
    frame.toBlob(resolve, "image/jpeg", 0.7));
  const update = await sendFrame(live.id, blob, began - t0);
  picture.current?.getContext("2d")?.drawImage(frame, 0, 0, size.w, size.h);
  draw(update.landmarks, side, live);                      // that frame's own skeleton
  if (update.cues.length > 0) say(update.cues.at(-1));     // optional spoken tip
  const wait = 1000 / live.frame_rate - (performance.now() - began);
  if (wait > 0) await sleep(wait);
}""")
    r.p("Each of the 46 library exercises also has its own line figure, drawn in code from one shared skeleton so that all figures share proportions and line weight. Each pose is a set of segment directions taken from the exercise's starting position and steps, and every figure is labelled as a general position, not a form standard.")

    r.h2("5.4 Backend Implementation")
    r.p("The backend is a Flask application served by Waitress. It is created by a factory function so that tests can replace the pose model with a fake one and point the database at a temporary file. Routes are declared with a single decorator that validates input with Pydantic, wraps output in a standard `{\"data\": ...}` shape and records itself for the OpenAPI description. Every error uses one shape: `{\"error\": {\"code\", \"message\", \"details\"}}`.")
    r.code("""@route(bp, "/live/sessions", "POST",
       summary="Start a live form check from a camera", tag="Live",
       body=LiveStart, response=LiveSessionOut, status=201, errors=(403, 404, 503))
def start_session(body: LiveStart) -> LiveSessionOut:
    spec = get_exercise(body.exercise)
    if body.profile_id is not None:
        require_safety_acceptance(profile_or_404(body.profile_id))
    session_id, session = live().start(spec.id, body.profile_id)
    return LiveSessionOut(id=session_id, exercise=spec.id, ...)""")
    r.p("Uploaded videos are analysed by a **job manager** with one background worker and a queue of at most three waiting jobs. The browser polls the job for its stage and progress. The job manager owns all temporary media: it deletes the uploaded original when analysis ends, keeps the standard copy for one hour for replay, and deletes it earlier on request or whenever the server stops or starts.")
    r.p("The **trainer** implements the plan generator. Its hard safety filter is four plain tests that every exercise in every plan must pass:")
    r.code('''def is_exercise_allowed(exercise: Exercise, profile: Profile, *,
                        ignore_limitations=False) -> bool:
    """The hard safety filter. Every exercise in any plan must pass this."""
    if profile.age_group in exercise.not_for_ages:
        return False
    if _EQUIPMENT_ORDER[exercise.equipment] > _EQUIPMENT_ORDER[profile.equipment]:
        return False
    if exercise.impact not in _allowed_impact(profile):
        return False
    if not ignore_limitations and set(exercise.avoid_if) & set(profile.limitations):
        return False
    return True''')
    r.p("Progression suggestions follow a fixed order in which the first matching rule wins: pain reported last time steps back and suggests seeing a doctor; two hard sessions that fell short step back; too few logged sessions asks for more data; a flagged form check holds progression; not reaching the target keeps going; and reaching the top of the target for the required streak suggests a harder variation. Suggestions are never applied automatically.")

    r.h2("5.5 Computer Vision Module")
    r.p("The computer vision module is the heart of the system. It is built as a pipeline of small modules, each with one job, and every exercise is a small class on a shared contract, so the pipeline never needs to know which exercise it is running:")
    r.code('''@dataclass
class ExerciseSpec:
    id: str = ""
    name: str = ""
    mode: str = "reps"                        # "reps" or "hold"
    views: tuple[str, ...] = ("side",)          # views it can be judged from
    requirements: tuple[Requirement, ...] = ()  # body parts that must be seen
    metrics: tuple[Metric, ...] = ()            # one number per rep

    def build_series(self, ctx, view) -> dict[str, Series]: ...
    def rep_signal(self, ctx, series, view) -> RepSignal: ...
    def plausibility(self, ctx, series, reps, view) -> str | None: ...
    def photo_phase(self, ctx, series, view) -> str: ...  # bottom, top or transition''')
    r.p("**Joint angles.** The angle at a joint B between segments BA and BC uses the two-argument arctangent of their cross and dot products, which stays accurate near 0 and 180 degrees. Torso lean is the tilt of the shoulder-to-hip segment from vertical, and hip sag is how far the shoulder–hip–ankle line bends from straight. Lengths such as heel lift are divided by the person's own shin length, so they do not depend on distance from the camera.")
    r.p("**Camera view.** For every frame the engine compares the average width of the shoulders and hips with the torso length, and takes the median over the clip. A ratio below 0.42 means a side view, above 0.62 a front view, and anything between is an in-between angle, which still gives repetitions and tempo but no joint-angle checks.")
    r.p("**Signal cleaning.** Left and right limbs are swapped back when crossing the labels explains the motion from the previous frame with less than half the distance; gaps of up to 0.33 seconds are filled by interpolation; and each run is smoothed with a Savitzky–Golay filter of order 2 over about 0.23 seconds.")
    r.p("**Repetition counting.** Levels adapt to the clip's own range: with span = P95 − P5, a repetition starts when the signal falls below P95 − 0.50 × span and ends when it rises above P95 − 0.25 × span. Using two different levels stops small wobbles from counting twice. A repetition must last between 0.5 and 20 seconds. A second, independent method counts valleys with SciPy's peak finder; if the two counts differ by two or more, the count is shown as approximate.")
    r.p("**Form checks.** Each check reads one number per repetition from a series over one phase of the repetition, such as the minimum knee angle within 0.1 seconds of the bottom. Thresholds and wording live in JSON files. This is the real squat depth rule:")
    r.code('''{
  "id": "squat_depth",
  "title": "Squat depth",
  "metric": "knee_angle_bottom",
  "views": ["side"],
  "better": "lower",
  "good": 100,
  "flag": 120,
  "message_issue": "Your knee stayed at about {value:.0f} degrees at the bottom, ...",
  "cue": "Sit a little lower, as far as is comfortable, while keeping your heels down."
}''')
    r.p("A repetition is graded good at or better than the good level, a possible issue at or past the flag level, and borderline in between. A check reports a possible issue only when at least half of the repetitions it could assess show it, and it refuses to judge when fewer than half of its samples were seen clearly. The four exercises carry 22 checks in total: six for the squat, five for the push-up, three for the plank, six for the lunge, and two shared checks for consistent depth and steady tempo.")
    r.p("**Live sessions.** Webcam frames arrive unevenly, so each judgement resamples them onto an even 15 frames-per-second grid and keeps only the longest steady stretch, where the shin length stays within a factor of 1.35 of its usual value. Walking to and from the laptop is therefore left out, while a real camera jump inside the set is still refused. The judgement uses the same function as uploaded videos (shortened):")
    r.code('''def add_frame(self, rgb: np.ndarray, timestamp_ms: int) -> LiveUpdate:
    if self.elapsed_s >= self.max_duration_s:            # 3-minute limit
        return LiveUpdate(elapsed_s=round(self.elapsed_s, 2), limit_reached=True)
    image, world, visibility = self._stream.process(rgb, timestamp_ms)
    ...                             # keep landmarks; count people every 4 s
    update = LiveUpdate(elapsed_s=..., landmarks=_frame_row(image, visibility))
    if (self._snapshot_at is None
            or timestamp_ms - self._snapshot_at >= SNAPSHOT_EVERY_MS):
        result = self._analyse()    # the same pipeline as an upload
        update.cues = self._new_cues(result)
    return update''')

    r.h2("5.6 Database Implementation")
    r.p("All persistent data is stored in one local SQLite file. There are six tables: profiles, plans, workouts, workout entries, analyses and variation overrides. Every table refers to a profile with `ON DELETE CASCADE`, so deleting a profile removes everything about that person in one step.")
    r.p("A saved form check stores its status, camera view, repetition count, hold time, mean range of motion, the status of every check and the full result as JSON, but never the per-frame series or the skeleton track:")
    r.code('# Bulky per-frame data is left out:\nresult.model_dump_json(exclude={"series", "pose_track"})')
    r.p("Workout entries store the amounts performed in each set, the target range, how the session felt and whether anything hurt. These fields feed the progress summaries and the progression rules directly.")

    r.h2("5.7 Integration of Modules")
    r.p("The modules are integrated through two contracts. Between the engine and every interface, the versioned `AnalysisResult` carries the status, reasons, camera view, quality figures, repetitions, findings and, for replay, the skeleton track. Between the API and the web interface, the OpenAPI description generates the TypeScript types. After any change to an API shape, the description is exported and the types are regenerated, and a test fails if the stored description no longer matches the code.")
    r.p("The same engine serves three interfaces: the React application through the API, the command line (`formvision clip.mp4 --exercise squat`) and the temporary Streamlit interface used during development. Live mode reuses the same `analyse_pose` function as uploads, so live and uploaded checks always agree.")

    r.h2("5.8 Testing and Debugging")
    r.p("Testing was carried out throughout development rather than only at the end. Fast logic tests ran after every change to the engine, and slower real-footage tests ran at checkpoints. Debugging used review images that show the frames and joint-angle signals of a clip, which made it possible to confirm repetition counts by eye before writing them into tests. Several real issues were found and fixed this way, including:")
    r.bullets([
        "frames with padded rows that silently made the pose model detect nobody, fixed by passing every frame through a contiguous-array helper;",
        "an overlay that drifted out of sync on long clips because the frame rate was rounded, fixed by measuring the frame rate over the whole clip;",
        "plans that once contained fifteen minutes of continuous jump squats, found by reading sample plans and fixed with a rule that keeps jumping short;",
        "live sets refused because walking to the laptop looked like a camera zoom, fixed by judging only the steady stretch; and",
        "a live skeleton that lagged and sat off the body, fixed by drawing each analysed frame with its own skeleton.",
    ])


def chapter6(r: Report):
    r.chapter(6, "Testing")
    r.h2("6.1 Why Testing is Critical")
    r.p("Testing is one of the most important phases of any software project, and especially of one that gives people feedback on their bodies. A wrong repetition count, a check that fires from the wrong camera view, or a plan that includes an unsuitable exercise would undermine trust and could cause harm. Testing ensures that the system behaves correctly, refuses what it cannot judge, and keeps people safe.")
    r.p("The project distinguishes clearly between two kinds of evidence. Synthetic tests use stick-figure poses with known angles, so they prove that the logic is correct, but they say nothing about the accuracy of the pose model. Real-footage tests use actual video clips, with repetition counts confirmed by eye. Accuracy figures are reported only from real footage and only for the people filmed.")

    r.h2("6.2 Objectives of Testing")
    r.p("The testing phase was carried out with the following objectives:")
    r.bullets([
        "To verify that every function of the system works correctly.",
        "To ensure accurate repetition counting and correct grading of every form check.",
        "To confirm that clips which cannot be judged fairly are refused with the right reason.",
        "To prove that no generated plan ever breaks a safety rule.",
        "To check that temporary media is always deleted and that only measurements are saved.",
        "To ensure that the API and the web interface stay consistent with each other.",
        "To check accessibility, phone layouts and keyboard use in the web interface.",
    ])

    r.h2("6.3 Types of Testing Performed")
    r.p("**1. Unit testing.** Individual functions were tested in isolation: joint-angle geometry, left and right swap repair, repetition counting, camera-view detection, rule grading, the plan safety filter and the progression rules. These tests run in seconds and were run after every change.")
    r.p("**2. Integration testing.** The API was tested through its real routes with a fake pose backend, covering every route, error shape, upload limit, the life of a background job and the deletion of temporary media. Four further tests run complete uploads through the real pose model.")
    r.p("**3. System testing.** The whole application was tested end to end with Playwright in Microsoft Edge, against the real API and pose model: the full user journey, the synced replay, the honest “couldn't assess” states and a design review of every screen at five screen sizes.")
    r.p("**4. Real-footage validation.** Seventeen tests run the engine on real public video clips, confirming repetition counts, refusals of edited, group and wrong-exercise clips, and plank holds. These were last run in full during this report's preparation, and all seventeen passed.")
    r.p("**5. Safety (property) testing.** The plan generator was run across about 15,000 combinations of age group, level, goal, equipment, time and limitations, checking that no plan ever breaks a safety rule.")
    r.table(["Test suite", "Tests", "What it proves"], [
        ["API", "62", "Every route, error shape, upload limits, job life cycle, media deletion, API description drift"],
        ["Trainer", "57", "Plan safety across about 15,000 profiles; progression rules; progress from logged data only"],
        ["Engine logic", "48", "Geometry, signal cleaning, repetition counting, every quality gate and check"],
        ["Real footage", "17", "Repetition counts, refusals and plank holds on real video"],
        ["Evaluation", "17", "Scoring, threshold evidence, speed and saved reports"],
        ["Live API", "10", "Live sessions over HTTP: start, frames, finish, save and bad input"],
        ["Store", "10", "SQLite storage; deleting a profile removes all its data"],
        ["Live engine", "9", "Uneven frames, per-repetition tips, walking left out"],
        ["Streamlit page", "7", "The temporary test interface still runs"],
        ["API integration", "4", "Complete uploads with the real pose model"],
        ["Frontend (Vitest)", "55", "Frame mapping, summaries, contrast, exercise figures, live helpers"],
    ], [1.6, 0.7, 4.2])
    r.p("In total the project has **241 Python tests and 55 frontend tests**. Representative test cases are described below in detail.")

    cases = [
        ("Squat Repetition Counting on Real Footage", "Verify that the system counts squats correctly on a real side-view clip", "Public clip of six side-view squats with a frontal raise", "6 repetitions, side view, squat depth good", "6 repetitions counted with high confidence; depth graded good"),
        ("Push-up Repetition Counting", "Verify repetition counting for push-ups on real footage", "Public clip of interval push-ups filmed from the side", "6 repetitions with high confidence; depth and lockout good", "6 repetitions counted; both checks good"),
        ("Shallow Squat Detection", "Check that a shallow squat is flagged", "Synthetic squats bottoming at a 135 degree knee angle", "Squat depth reported as a possible issue with a cue", "Possible issue reported on every repetition"),
        ("Checks from the Wrong Camera View", "Ensure that side-only checks are not faked from the front", "Front-view squat", "Depth, torso and heel checks report that they could not be assessed", "All side-only checks reported as couldn't assess"),
        ("In-between Camera Angle", "Check honest behaviour at an angle between side and front", "Real squat clip filmed at an angle", "Repetitions counted, joint-angle checks not run", "2 repetitions counted; every joint-angle check said it could not run"),
        ("Wrong Exercise Selected", "Check that a mismatched exercise is refused", "Real push-up clip analysed as a squat", "Unsupported movement with a reason", "Refused as unsupported movement"),
        ("Edited Footage", "Check that edited video is refused", "Real lunge video with camera cuts", "Couldn't assess: the camera moves or cuts", "Refused with that reason"),
        ("More than One Person", "Check that clips with several people are refused", "Two people detected in frame", "Couldn't assess: more than one person", "Refused with that reason"),
        ("Plan Safety", "Ensure that no plan breaks a safety rule", "About 15,000 profile combinations", "No unsuitable exercise; warm-up and cool-down always present", "No safety rule broken in any plan"),
        ("Teen Supervision", "Ensure that teenagers confirm adult supervision", "Teen profile without supervision confirmed", "Plan refused until supervision is confirmed", "Plan refused with the right message"),
        ("Pain Reported in a Workout", "Check the progression response to pain", "Workout log with pain reported", "Step back to an easier variation and suggest seeing a doctor", "Step-back suggestion with doctor advice"),
        ("Live Set with Walking", "Check that walking to and from the laptop is left out", "Live session: walk in, five repetitions, walk out", "5 repetitions; walking reported as left out", "5 repetitions judged; the trimmed part was reported"),
        ("Invalid Live Frames", "Check handling of bad input in live mode", "A non-image frame, an oversized frame and a bad timestamp", "Clear errors (415, 413 and 422)", "Each refused with the right error"),
    ]
    for n, (title, objective, test_input, expected, result) in enumerate(cases, 1):
        r.h3(f"Test Case {n}: {title}")
        r.bullets([
            f"**Test Case ID:** TC_{n:02d}",
            f"**Objective:** {objective}",
            f"**Input:** {test_input}",
            f"**Expected Output:** {expected}",
            f"**Result:** {result}",
        ], keep_together=True)


def chapter7(r: Report):
    r.chapter(7, "Results and Snapshots")
    r.h2("7.1 Why the Final Results Matter")
    r.p("After completing all phases of the project, including the computer vision engine, the trainer, the API, the web interface and live mode, it is important to evaluate the outcome honestly. The results show what the system can already do reliably, where its accuracy has been confirmed, and what remains to be measured before its form feedback can be trusted without qualification.")

    r.h2("7.2 System Output")
    r.p("For every video, the system produces a result containing the repetition count and its confidence, the camera view, the range of motion and duration of every repetition, the status of every form check with its measured value, reason and cue, the three most important findings, and the skeleton track for replay. For a plank it reports the hold time and the time spent in good form. For a photo it reports which phase of the movement the photo shows and judges only the checks for that phase.")
    r.p("The trainer produces a weekly plan with sessions, exercises, sets, repetitions, rest and a reason for each choice, together with a comparison against WHO guidance. The progress screens show workouts per week, the best sets of each exercise, form-check results over time and progression suggestions once enough sessions have been logged.")

    r.h2("7.3 Accuracy")
    r.p("Repetition counting has been validated on real footage. On public side-view clips, the system counted six squats and six push-ups correctly, with the count confirmed by eye and the two counting methods in agreement. It correctly refused edited, crowded and wrong-exercise clips, counted repetitions while refusing joint-angle checks at an in-between angle, and timed plank holds without false alarms on five side and in-between plank clips.")
    r.p("The accuracy of **form-fault detection** has not yet been measured. Doing so needs labelled clips in which each fault is performed deliberately. A filming plan of 30 labelled clips (18 of them high priority), six refusal clips and seven photos is ready, along with an evaluation tool that saves per-clip measurements, threshold evidence and speed. The targets are at least 90% of clips counted within one repetition, and for every check a precision of at least 0.80 and a recall of at least 0.70. Checks that miss their targets will be removed or demoted, not loosened. Until then every finding is presented as a possible issue, and accuracy will be reported only for the people filmed.")

    r.h2("7.4 Performance")
    r.p("On the development laptop, a 51-second clip was processed in 0.87 times its own length and a 7-second clip in 1.44 times, within the target of at most twice the clip's length. In live mode, frames reached the server about every 75 milliseconds, about 13 frames a second, and the server took about 21 milliseconds per frame, with 90% of frames within 33 milliseconds. The web interface kept the display's full refresh rate during replay with no long tasks. Performance on a minimum-specification 8 GB laptop is still to be measured.")

    r.h2("7.5 Usability")
    r.p("The interface was designed for people of all ages. It uses a typeface designed for low vision, strong contrast in both themes, targets of at least 44 pixels on phones, visible keyboard focus and reduced motion when requested. An automated accessibility check found no serious problems in either theme, and every screen was checked at five sizes from 320 × 568 to 1920 × 1080 with no sideways scrolling. A formal usability study with the System Usability Scale, with a target score of at least 68, is planned with real users.")

    r.h2("7.6 Comparison with Existing Systems")
    r.p("Compared with typical fitness apps and video-analysis tools, FORMVISION AI differs in several ways:")
    r.table(["Aspect", "Typical existing tools", "FORMVISION AI"], [
        ["Camera view", "Often judge every check from any view", "Each check runs only from the view where it can be measured"],
        ["Unjudgeable clips", "Usually analysed anyway", "Refused with a reason and filming advice"],
        ["Feedback", "Scores or labels with little explanation", "Measured value, reason and a cue for each finding"],
        ["Privacy", "Video often uploaded to a server", "Runs offline; no video is stored"],
        ["Hardware", "Accurate models often need a GPU", "Runs on an ordinary laptop CPU"],
        ["Personalisation", "Generic plans", "Plans adapted to age, level, goal, equipment, time and limitations, with a hard safety filter"],
        ["Progress", "Sometimes estimated", "Computed only from logged workouts and saved checks"],
    ], [1.4, 2.4, 2.7])

    r.p("The snapshots below show the main screens. They were captured by the automated design review with a test profile and public sample clips, before the exercise figures were added to the plan.", indent=True)
    r.figure("fig7_1_today.png", "Fig 7.1 Today page", width=6.0, new_page=True)
    r.figure("fig7_2_plan.png", "Fig 7.2 Weekly plan", width=6.0)
    r.figure("fig7_3_check.png", "Fig 7.3 Form check page", width=6.0, new_page=True)
    r.figure("fig7_4_results.png", "Fig 7.4 Results with synced form replay", width=6.0)
    r.figure("fig7_5_oblique.png", "Fig 7.5 Result from an in-between camera angle", width=6.0, new_page=True)
    r.figure("fig7_6_refused.png", "Fig 7.6 Clip refused as the wrong exercise", width=6.0)
    r.figure("fig7_7_live.png", "Fig 7.7 Live check with skeleton overlay", width=5.6, new_page=True)
    r.figure("fig7_8_progress.png", "Fig 7.8 Progress page", width=6.0)
