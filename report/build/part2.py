"""Chapters 3 and 4: requirement analysis and system design."""

from docbuilder import Report


def chapter3(r: Report):
    r.chapter(3, "Requirement Analysis")
    r.h2("3.1 Why Requirement Analysis is Important")
    r.p("Before starting the implementation, it was important to understand exactly what the system must do, who it is for, and under what conditions it must run. Requirement analysis turns the broad aims of the project into precise, testable statements. It also sets the boundaries of the project: what the system will do, what it will deliberately not attempt, and which qualities, such as privacy and speed, it must keep throughout.")
    r.p("For FORMVISION AI the requirements come from the project synopsis, which lists the expected outcomes, the profile inputs, the plan rules, the library content, the age and level guidance, the required safety notice and the hardware limit. The analysis identified four groups of users with different needs, the hardware and software the system needs, fourteen functional requirements and ten non-functional requirements. Every requirement is traced to the part of the system that meets it.")
    r.p("The system serves four groups of users:")
    r.table(["User group", "Age band", "What they need from the system"], [
        ["Teenagers", "13 to 17", "Bodyweight, technique-first plans with light loads; adult supervision confirmed before any plan is given"],
        ["Adult beginners", "18 to 59", "Basic variations, short sessions, clear cues and a reason for every exercise"],
        ["Experienced trainees (intermediate, advanced, veteran)", "18 and over", "Harder variations, progression suggestions and joint-friendly options"],
        ["Older adults", "60 and over", "Low-impact moves, balance and mobility work, slower progression, large readable text"],
    ], [1.8, 1.0, 3.7])
    r.p("Children under 13 are not supported. The age bands are working defaults to be confirmed with the project guide. The use case diagram below shows how a person interacts with the system, and the camera that feeds the two form-check use cases.")
    r.figure("fig3_1_use_case.png", "Fig 3.1 Use case diagram", width=5.9)

    r.h2("3.2 Hardware Requirements")
    r.p("A key requirement of the synopsis is that the system must run on a **standard laptop with 8 GB of RAM and no dedicated GPU**. This requirement shaped many design decisions. The pose model was chosen because it runs in real time on a CPU, uploaded videos are processed by a single background worker so that analysis never competes with itself for memory, and video is converted to a standard size of at most 1280 pixels on its long edge and 30 frames per second before analysis.")
    r.table(["Component", "Requirement", "Reason"], [
        ["Processor", "A modern multi-core laptop CPU (x86-64)", "Pose estimation runs on the CPU; no GPU is used"],
        ["Memory (RAM)", "8 GB minimum", "Required by the synopsis; one analysis runs at a time"],
        ["Graphics", "No dedicated GPU required", "The MediaPipe Pose Landmarker runs on the CPU"],
        ["Storage", "A few gigabytes free", "Python environment, Node.js packages, the pose model files and the local database"],
        ["Camera", "Any phone camera, or a laptop webcam for live mode", "Videos can be filmed on a phone and uploaded; live mode uses the webcam"],
        ["Display", "Laptop screen or phone browser", "The interface works from 320 px phone width to desktop"],
        ["Network", "None required", "Everything runs locally; a home Wi-Fi network is needed only to open the app on a phone"],
    ], [1.3, 2.4, 2.8])
    r.p("Development and testing were carried out on a Windows 11 laptop with a 16-thread AMD processor. On this machine a 51-second clip was analysed in 0.87 times its own length and live mode reached about 13 frames a second. Speed on a minimum-specification 8 GB laptop is still to be measured as part of the evaluation.")
    r.p("A stable setup also matters for filming. The camera must stay still on a tripod or a steady surface, at hip height for squats and lunges and at floor height for push-ups and planks, about 2 to 3 metres from the person, with the whole body in frame. These conditions are part of the system's camera guidance and are checked automatically by the quality gates.")

    r.h2("3.3 Software Requirements")
    r.p("The software stack was chosen to keep all business logic in Python, to run fully offline, and to give the browser interface types generated directly from the API. Exact versions are pinned so that the system behaves the same on every machine.")
    r.table(["Software", "Version", "Purpose"], [
        ["Operating system", "Windows 11 (developed and tested)", "Runs Python, Node.js and the browser"],
        ["Python", "3.11 or newer (3.13 used)", "Core engine, trainer, API and tests"],
        ["MediaPipe", "1.2.2", "Pose Landmarker (Tasks API), 33 landmarks per frame"],
        ["PyAV", "19.0.2", "Reads any video and writes the standard H.264 copy"],
        ["NumPy, SciPy", "2.5.4, 1.18.1", "Signal processing, smoothing and peak detection"],
        ["Pydantic", "2.14.3", "Validated data models and the versioned result contract"],
        ["SQLite", "Built into Python", "Local storage of profiles, plans, workouts and saved checks"],
        ["Flask, Waitress", "3.1.2, 3.0.2", "HTTP API and production web server"],
        ["Node.js", "22", "Builds the web interface"],
        ["React, React Router", "19.3.1, 7.18.5", "User interface and screen routing"],
        ["TypeScript, Vite", "5.9.3, 8.3.6", "Strictly typed code and fast builds"],
        ["Tailwind CSS", "4.3.5", "Styling with a custom design system"],
        ["TanStack Query", "5.107.1", "Server data, caching and polling"],
        ["d3-scale, d3-shape, Motion", "4.0.3, 3.2.1, 14.10.1", "Custom SVG charts and animation"],
        ["pytest, Vitest, Playwright", "9.2.0, 5.1.0, 1.65.0", "Python, frontend and end-to-end tests"],
        ["Microsoft Edge", "Current", "Plays H.264 replays; used by the end-to-end tests"],
    ], [1.9, 1.8, 2.8])
    r.p("The system is organised as a set of logical software components: the **computer vision engine**, which turns video into measurements and findings; the **trainer**, which holds the exercise library, plan generator and progression rules; the **store**, which keeps data in SQLite; the **API layer**, which exposes everything over HTTP and runs analyses in the background; and the **web interface**, which displays results. A temporary Streamlit interface was used during early development to test the engine.")
    r.p("Curated content is kept in JSON files rather than in code: `content/exercises.json` holds the 46 library exercises and routines, `content/plan_rules.json` holds the planning rules, and `content/rules/<exercise>.json` holds the thresholds and wording of every form check. This allows a trainer to review the content and allows thresholds to be tuned without changing the program.")

    r.h2("3.4 Functional Requirements (System Features)")
    r.p("Functional requirements define what the system must do. They are listed below with the part of the system that meets each one.")
    r.table(["ID", "Requirement", "Where it is met"], [
        ["FR1", "Create, edit and delete profiles with age group, level, goal, equipment, weekly time and limitations", "Setup screens and the profiles API"],
        ["FR2", "Refuse guidance until the safety notice is accepted, and for teenagers until adult supervision is confirmed", "Safety check in the planner"],
        ["FR3", "Generate a weekly plan with exercises, sets, repetitions, rest and a schedule", "Plan generator"],
        ["FR4", "Never include an exercise unsuitable for the person's age, equipment, impact level or limitations", "Hard safety filter"],
        ["FR5", "Provide a library of exercises with muscles, steps, breathing, mistakes, safety tips and variations", "Exercise library and its screens"],
        ["FR6", "Accept a video or photo of a squat, push-up, plank or lunge and analyse it in the background", "Analysis jobs API and job manager"],
        ["FR7", "Detect body landmarks and compute joint angles and alignment", "Pose backend and geometry module"],
        ["FR8", "Count repetitions and measure range of motion, or time a plank hold", "Repetition counter and hold analysis"],
        ["FR9", "Report possible form issues with a reason and a cue, only from valid camera views", "Rules engine and rule files"],
        ["FR10", "Refuse clips that cannot be judged, with the reason and how to film again", "Quality gates"],
        ["FR11", "Show the video with a synced skeleton, angle readouts and a repetition timeline", "Results screen and replay module"],
        ["FR12", "Check form live from a webcam, with per-repetition tips", "Live mode"],
        ["FR13", "Log workouts and show progress from logged data only", "Workout log and progress summary"],
        ["FR14", "Suggest progressions from logs and saved checks, applied only when the person accepts", "Progression rules and accept route"],
    ], [0.6, 3.6, 2.3])
    r.p("The most important functional requirement is **honest form analysis**. When a clip arrives, the system must decide whether it can be judged at all, which camera view it shows, whether the movement matches the selected exercise, how many repetitions were performed, and which checks can run from that view. Only then may it grade the checks. Every result carries the reasons behind it, so the person understands both what was found and what could not be checked.")
    r.p("A second key requirement is **safe personalisation**. The plan must reflect the person's profile: teenagers receive bodyweight, technique-first plans; older adults receive low-impact plans with balance and mobility; beginners receive short sessions with basic variations; and experienced trainees receive harder variations. A self-reported limitation, such as a knee or wrist problem, must remove every exercise tagged against it, and the plan must explain why.")
    r.p("Finally, the system must support **user interaction and feedback**: replaying a result at slow speed or frame by frame, deleting a video immediately, saving checks to a history, logging how a session felt and whether anything hurt, and accepting or ignoring progression suggestions.")

    r.h2("3.5 Non-Functional Requirements")
    r.p("Non-functional requirements describe how well the system must work. They cover speed, privacy, honesty, accessibility and maintainability.")
    r.table(["ID", "Quality", "Requirement", "How it is met"], [
        ["NFR1", "Hardware", "Runs on a laptop with 8 GB of RAM and no GPU", "CPU-only pose model; one analysis worker"],
        ["NFR2", "Speed", "Analysis within 2 times the clip's length", "0.87 to 1.44 times measured; to be confirmed on an 8 GB laptop"],
        ["NFR3", "Responsiveness", "Live skeleton smooth enough to follow", "About 13 frames a second; about 21 ms server time per frame"],
        ["NFR4", "Privacy", "No video stored; data stays on the laptop", "Temporary media deleted; only measurements saved"],
        ["NFR5", "Honesty", "Never report a result the camera cannot support", "Per-view checks, quality gates, “couldn't assess”"],
        ["NFR6", "Accessibility", "Usable by older adults and at phone width", "AA contrast, 44 px targets, keyboard focus, reduced motion"],
        ["NFR7", "Offline use", "Works with no internet connection", "No online fonts or scripts; local model files"],
        ["NFR8", "Maintainability", "Thresholds and wording editable without code changes", "JSON content files; one module per exercise"],
        ["NFR9", "Reliability", "One failing upload cannot stop the system", "Background jobs, a queue of three, clear failure states"],
        ["NFR10", "Safety", "Plans respect age, level and limitations", "Hard filter tested across about 15,000 profiles"],
    ], [0.6, 1.1, 2.4, 2.4])
    r.p("**Performance** is measured as processing time divided by clip length, with a target of at most two. Because pose results are cached per file, re-scoring a clip after a threshold change takes seconds. In live mode the browser keeps only one frame in flight at a time, so the frame rate adapts automatically to the speed of the laptop.")
    r.p("**Privacy** is treated as a design requirement rather than a setting. Uploaded videos are deleted as soon as analysis ends; a standard copy is kept for at most one hour so the person can replay their result, and it is deleted earlier when they ask or when the server restarts. Live mode never writes a frame to disk. Deleting a profile removes every record about that person.")
    r.p("**Accessibility** follows from the users. Body text uses the Atkinson Hyperlegible Next typeface, designed for low vision; colour contrast meets the AA standard and is checked by a unit test; every control is at least 44 pixels on phones; keyboard focus is always visible; and animation is reduced for people who ask for it.")
    r.p("**Maintainability and portability** come from a clear separation of layers. The Python core never imports any user-interface code, so the same engine serves the web interface, the command line and the test interface. The API documents itself, and the interface's types are generated from that documentation, so a change on one side cannot silently break the other.")


def chapter4(r: Report):
    r.chapter(4, "System Design")
    r.h2("4.1 Why System Design is Crucial")
    r.p("Before starting the implementation, time was spent planning how the different components of the system would work together. A clear design keeps each part simple, makes the system easier to test, and ensures that the most important rules, such as never storing video and never judging from the wrong camera view, are enforced in one place rather than scattered through the code.")
    r.p("The central design decision was to keep **all business logic in one Python core package** that knows nothing about any user interface. The web interface, the command line and the temporary test interface all reuse the same engine. A second decision was to make **one versioned result contract**, the `AnalysisResult`, the only thing that passes from the engine to any interface. A third was to store all thresholds and feedback text in data files, so the rules can be reviewed and tuned without touching code.")

    r.h2("4.2 High Level System Architecture")
    r.p("The system is organised in three layers: a React web application that only displays results, a thin Flask API, and the Python core package that holds all the logic. The core is divided into the engine, the trainer and the store, and it depends on three local resources: the MediaPipe pose model, the curated JSON content and the SQLite database file.")
    r.figure("fig4_1_architecture.png", "Fig 4.1 High level system architecture", width=6.2)
    r.p("**1. Presentation layer (web interface).** The React application provides fifteen screens: onboarding, today's session, the weekly plan, workout logging, the exercise library, uploading a video or photo, job progress, results with the synced form replay, live checking, history and progress, and the profile page. It contains no business logic: every number it shows comes from the API.")
    r.p("**2. API layer.** The Flask application exposes 29 routes under `/api/v1`. Every route validates its input, wraps its output in one standard shape and documents itself, so the API description cannot drift from the code. A job manager runs uploaded analyses on one background worker, and a live manager runs one camera session at a time.")
    r.p("**3. Application layer (core processing).** The engine turns media into measurements and findings: it converts video, runs the pose model, cleans signals, applies quality gates, detects the camera view, counts repetitions and grades the checks. The trainer loads the exercise library, generates plans through the safety filter, summarises progress and suggests progressions. The store keeps all persistent data in SQLite.")
    r.p("**4. Data layer.** The pose model files, the JSON content and the database file live on the laptop. No video is ever written to the database; it holds only profiles, plans, workout logs and the measurements of saved checks.")

    r.h2("4.3 Step-by-Step System Workflow")
    r.p("The system operates through a structured sequence of steps that turns raw camera input into honest, useful feedback. The workflow for an uploaded video is shown below; the same pipeline also judges live sets and, in a reduced form, single photos.")
    r.figure("fig4_2_cv_pipeline.png", "Fig 4.2 Computer vision pipeline", width=5.2)
    r.p("The workflow begins when the **user uploads a video or photo** and selects the exercise. The file is saved under a random job identifier, never under its own name, and a background job is created so that the web server never waits on video processing.")
    r.p("Next, the engine creates a **standard copy** of the video: upright, H.264-encoded, at most 1280 pixels on its long edge and 30 frames per second. This same file is both analysed and played back, so skeleton frames match the video frame for frame by construction.")
    r.p("The **pose model** then finds 33 landmarks in every frame. The results are cached per file and model, so the slowest step is never repeated unnecessarily. The engine **cleans the signals** by repairing left and right swaps, filling short gaps and smoothing each landmark track.")
    r.p("The cleaned data passes through the **quality gates**. A clip shorter than 2 seconds, one in which the person is tracked in fewer than 60% of frames, one with more than one person, one where the body covers less than a quarter of the frame, or one where the camera zooms, moves or cuts, is refused with a plain reason and filming advice. The engine then detects the **camera view** and checks that the movement matches the selected exercise.")
    r.p("Finally, the engine **counts repetitions** (or times a plank hold), measures each repetition, **grades the form checks** that are valid for this view, ranks the three most important findings and assembles the `AnalysisResult`. If the person has a profile, the measurements are saved to their history; the uploaded original is deleted as soon as the job ends.")
    r.p("Each upload becomes a job with a clear life cycle, shown below. A clip that cannot be judged still ends as **completed**, with its analysis status explaining why; **failed** is kept for files that cannot be processed at all.")
    r.figure("fig4_3_job_states.png", "Fig 4.3 States of an analysis job", width=6.2)
    r.p("**Live checking** follows a different path, shown below. The browser sends each camera frame to the server, which returns that frame's skeleton immediately. About once a second, the whole set so far is judged by exactly the same pipeline that judges uploaded videos, and any repetition that has just been flagged produces a short tip. When the person stops, the set is judged as a whole and saved.")
    r.figure("fig4_4_live_sequence.png", "Fig 4.4 Live check sequence", width=6.2)
    r.p("**Plan generation** is the second major workflow. The planner checks the safety conditions, lays out the week, picks one exercise per movement pattern, passes every choice through the hard safety filter, prescribes sets, repetitions and rest to fit the session time, adds a warm-up and cool-down, and compares the week with WHO guidance.")
    r.figure("fig4_5_plan_generation.png", "Fig 4.5 Plan generation workflow", width=5.6)
    r.p("All persistent data is organised around the person's profile. Every other table refers to a profile and is deleted automatically with it, which makes “delete all my data” both simple and complete. Saved checks keep only measurements and findings, never per-frame data or video.")
    r.figure("fig4_6_database.png", "Fig 4.6 Database design", width=6.0)
    r.p("In conclusion, the design separates presentation, API, logic and data cleanly, applies the most important rules in one place each, and makes every result traceable to the measurements and rules behind it.")
