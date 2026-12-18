"""Front matter and chapters 1 and 2, in the order and style of the NHCE sample report."""

import json
from pathlib import Path

from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.shared import Inches, Pt, RGBColor

from docbuilder import NAVY, Report, _set_font

STUDENTS = [("BHUVAN TEJ K", "1NH24CS044"), ("BHARATH M GOWDA", "1NH24CS040")]
FIGURE_PAGES = Path(__file__).with_name("figure_pages.json")  # Written after the first Word pass
TITLE = "FORMVISION AI: Personal Fitness Trainer with Form Correction and Motion Analysis"
TITLE_CAPS = "FORMVISION AI: PERSONAL FITNESS TRAINER WITH FORM CORRECTION AND MOTION ANALYSIS"
COURSE = "Societal Based Mini Project"
CODE = "24CSE57"
YEAR = "2026-27"

FIGURES = [
    "Fig 3.1 Use case diagram",
    "Fig 4.1 High level system architecture",
    "Fig 4.2 Computer vision pipeline",
    "Fig 4.3 States of an analysis job",
    "Fig 4.4 Live check sequence",
    "Fig 4.5 Plan generation workflow",
    "Fig 4.6 Database design",
    "Fig 7.1 Today page",
    "Fig 7.2 Weekly plan",
    "Fig 7.3 Form check page",
    "Fig 7.4 Results with synced form replay",
    "Fig 7.5 Result from an in-between camera angle",
    "Fig 7.6 Clip refused as the wrong exercise",
    "Fig 7.7 Live check with skeleton overlay",
    "Fig 7.8 Progress page",
]


def _line(r: Report, text: str, size: float, bold=False, italic=False, font="Calibri", colour=None, space_after=6, align=WD_ALIGN_PARAGRAPH.CENTER):
    para = r.doc.add_paragraph()
    para.alignment = align
    para.paragraph_format.space_after = Pt(space_after)
    para.paragraph_format.line_spacing = 1.15
    if text.startswith("[[") or "[[" in text:
        r._runs(para, text, size=size, font=font)
        for run in para.runs:
            run.bold, run.italic = bold, italic
        return para
    run = para.add_run(text)
    _set_font(run.font, font, size, bold=bold, italic=italic, colour=colour or RGBColor(0, 0, 0))
    return para


def cover(r: Report):
    logo = r.doc.add_paragraph()
    logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    logo.add_run().add_picture(str(r.assets / "nhce_logo.png"), width=Inches(6.2))
    _line(r, "", 12, space_after=18)
    _line(r, "A PROJECT REPORT", 12, bold=True)
    _line(r, "for", 12, italic=True)
    _line(r, f"{COURSE} – ({CODE})", 12, bold=True)
    _line(r, "on", 12, italic=True)
    _line(r, TITLE, 16, bold=True, space_after=10)
    _line(r, "Submitted by", 12, italic=True)
    for name, usn in STUDENTS:
        _line(r, name, 12, space_after=0)
        _line(r, f"USN: {usn}, SEM: 5", 12, space_after=4)
    _line(r, "", 12, space_after=4)
    _line(r, "In partial fulfilment for the award of the degree of", 12, italic=True, space_after=14)
    _line(r, "BACHELOR OF ENGINEERING", 14, bold=True)
    _line(r, "in", 12, italic=True, space_after=10)
    _line(r, "COMPUTER SCIENCE AND ENGINEERING", 22, bold=True, colour=NAVY, space_after=16)
    _line(r, f"Academic Year: {YEAR} (ODD SEM)", 18, bold=True)
    r.page_break()


def certificate(r: Report):
    logo = r.doc.add_paragraph()
    logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    logo.add_run().add_picture(str(r.assets / "nhce_logo.png"), width=Inches(6.2))
    _line(r, "", 12, space_after=24)
    _line(r, "CERTIFICATE", 28, bold=True, font="Times New Roman", colour=RGBColor(0x17, 0x36, 0x5D), space_after=24)
    para = r.doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    para.paragraph_format.line_spacing = 1.6
    parts = [
        (f"This is to certify that the {COURSE} ({CODE}) work titled “", False),
        (TITLE_CAPS + "”", True),
        (" is a Bonafide work carried out by ", False),
        (f"{STUDENTS[0][0]} ({STUDENTS[0][1]})", True),
        (" and ", False),
        (f"{STUDENTS[1][0]} ({STUDENTS[1][1]})", True),
    ]
    for text, bold in parts:
        run = para.add_run(text)
        _set_font(run.font, "Times New Roman", 13, bold=bold)
    for text, bold in [(" in partial fulfilment of the degree of ", False), ("Bachelor of Engineering", True), (" in ", False), ("COMPUTER SCIENCE AND ENGINEERING", True), (" of the New Horizon College of Engineering during the academic year ", False), (f"{YEAR}.", True)]:
        run = para.add_run(text)
        _set_font(run.font, "Times New Roman", 13, bold=bold)

    _line(r, "", 12, space_after=36)
    sig = r.doc.add_paragraph()
    sig.paragraph_format.tab_stops.add_tab_stop(Inches(6.5), 2)  # right-aligned
    run = sig.add_run("Signature of Reviewer\tSignature of HOD")
    _set_font(run.font, "Times New Roman", 14, bold=True)
    _line(r, "", 12, space_after=18)
    _line(r, "SEMESTER END EXAMINATION", 14, bold=True, font="Times New Roman", space_after=12)
    names = r.doc.add_paragraph()
    names.paragraph_format.tab_stops.add_tab_stop(Inches(6.5), 2)
    run = names.add_run("Name of the Examiner(s)\tSignature with date")
    _set_font(run.font, "Times New Roman", 13, italic=True)
    for n in ("1.", "2."):
        _line(r, n, 12, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=12)
    r.page_break()


def abstract(r: Report):
    r.front_heading("ABSTRACT")
    r.p("Poor exercise technique is a common reason for slow progress and avoidable strain, yet most people train without a coach who can watch them. This project presents **FORMVISION AI**, a personal fitness trainer that uses one ordinary camera to watch a person exercise, give feedback on their form, and build a safe, personalised weekly training plan.")
    r.p("The system estimates 33 body landmarks on every video frame with the MediaPipe Pose Landmarker. It repairs left and right swaps, fills short gaps and smooths the signals, and refuses any clip it cannot judge fairly: one that is too short, shows more than one person, shows the person too small, or comes from a moving or edited camera. For squats, push-ups, planks and lunges it counts repetitions with two independent methods, measures joint angles and range of motion for every repetition, and grades 22 rule-based form checks whose thresholds and wording are stored in editable data files. Each check runs only from the camera view where a single camera can measure it; anything else is reported honestly as “couldn't assess”.")
    r.p("A live mode analyses a set while it happens from a laptop webcam. It draws the skeleton on each analysed frame at about 13 frames a second and gives a short tip after each repetition, without recording any video. A rule-based planner turns a short profile (age group, level, goal, equipment, weekly time and limitations) into a weekly plan in which every exercise passes a hard safety filter, and it suggests progressions only from logged workouts and saved form checks.")
    r.p("The application is built as a Python core with a Flask API and a React and TypeScript web interface, and it runs fully offline on a standard laptop with no GPU. It is covered by 241 Python tests and 55 frontend tests, including plan safety tests across about 15,000 profile combinations. Repetition counting is validated on real side-view squat and push-up footage, while the accuracy of form-fault detection is still to be measured on labelled clips.")
    r.p("**Keywords:** human pose estimation, exercise form analysis, MediaPipe, repetition counting, rule-based feedback, personalised training plans.", indent=False)
    r.page_break()


def acknowledgement(r: Report):
    r.front_heading("ACKNOWLEDGEMENT")
    left = WD_ALIGN_PARAGRAPH.LEFT
    paragraphs = [
        "The satisfaction and euphoria that accompany the successful completion of any task would be impossible without the mention of the people who made it possible, whose constant guidance and encouragement crowned our efforts with success.",
        "We have great pleasure in expressing gratitude to **Dr. Mohan Manghnani**, Chairman, New Horizon Educational Institutions, for providing necessary infrastructure and creating good environment.",
        "We take this opportunity to express our profound gratitude to **Dr. Manjunatha**, Principal, New Horizon College of Engineering, for his constant support and encouragement.",
        "We would like to thank **Dr. R J Anandhi**, Professor and Vice-Principal Academics, NHCE, for her valuable guidance.",
        "We would like to thank **Dr. Uma Reddy N V**, Professor and Dean, Department of Computer Science and Engineering, for her constant support.",
        "We would also like to thank **Dr. Raja M**, Professor and HOD, Department of Computer Science and Engineering, for his constant support.",
        "We also express our gratitude to **Ms. Ashwini G B**, Assistant Professor, Dept. of CSE, our project guide for constantly monitoring the development of the project and setting up precise deadlines. Her valuable suggestions were the motivating factors in completing the work.",
        "Finally, a note of thanks to all the teaching and non-teaching staff of the department, for their cooperation extended to us, and our parents and friends, who helped us directly or indirectly in the course of the project work.",
    ]
    for text in paragraphs:
        r.p(text, indent=False, align=left)
    _line(r, "", 12, space_after=6)
    for k, (name, usn) in enumerate(STUDENTS):
        for text in (name, f"USN: {usn}"):
            para = r.doc.add_paragraph()
            para.paragraph_format.left_indent = Inches(4.2)
            para.paragraph_format.line_spacing = 1.15
            para.paragraph_format.space_before = Pt(8 if k and text == name else 0)
            para.paragraph_format.space_after = Pt(0)
            para.paragraph_format.keep_with_next = True
            run = para.add_run(text)
            run.bold = True
    r.page_break()


def contents(r: Report):
    _line(r, "TABLE OF CONTENTS", 16, bold=True, space_after=12)
    r.toc()
    r.front_heading("LIST OF FIGURES", new_page=True)
    pages = json.loads(FIGURE_PAGES.read_text(encoding="utf-8")) if FIGURE_PAGES.exists() else {}
    rows = []
    for fig in FIGURES:
        number, title = fig.split(" ", 2)[1], fig.split(" ", 2)[2]
        rows.append([number, title.upper(), str(pages.get(fig.upper(), ""))])
    r.table(["Figure No.", "Title", "Page No."], rows, [1.1, 4.3, 1.1], size=11.5, centre_columns=(0, 2))


def chapter1(r: Report):
    r.chapter(1, "Introduction", first=True)
    r.h2("1.1 Domain Introduction")
    r.p("Regular physical activity is one of the most effective ways to stay healthy at every age. The World Health Organization's 2020 guidelines advise adults to do 150 to 300 minutes of moderate aerobic activity every week, together with muscle-strengthening activity on at least two days, and they add balance and functional training for older adults. Strength training in particular builds muscle, supports the joints and keeps people independent as they age. Most people now do this training alone, at home or in a gym, following videos, apps or written instructions.")
    r.p("The hardest part of training alone is technique. A squat that stops well short of depth, hips that sag during a push-up or a plank, or a torso that folds forward in a lunge are easy for a coach to see but hard for the person to notice from the inside. Poor technique reduces the benefit of an exercise and can place unnecessary strain on the knees, hips and lower back. Personal coaching is the usual answer, but it is expensive, depends on a coach's time, and is not available to everyone.")
    r.p("At the same time, every laptop and phone now has a camera, and **human pose estimation** has become fast enough to run on an ordinary processor. A pose estimation model finds the positions of body joints, such as shoulders, hips, knees and ankles, in each frame of a video. From these points a program can measure joint angles, count repetitions and compare a movement with known guidelines. Modern on-device models such as Google's MediaPipe Pose Landmarker find 33 body landmarks in real time without a graphics card, which makes camera-based exercise feedback practical on everyday hardware.")
    r.p("This combination of a real need and newly accessible technology defines the domain of this project: **computer vision for exercise form analysis**, joined with rule-based personal training. The domain sits between sports science, which defines what good technique looks like, and computer vision, which measures what the camera can actually see. The central challenge of the domain is to give feedback that is useful without claiming more certainty than one camera can support.")
    r.p("FORMVISION AI works in this domain. It watches a person exercise through one ordinary camera, counts repetitions, measures range of motion, points out possible form issues with a short cue for each, and builds a safe weekly plan from a short profile. It runs entirely on the user's own laptop, and no video is ever stored.")

    r.h2("1.2 Problem Definition")
    r.p("People who train without supervision have no reliable way to know whether their technique is sound, how many good repetitions they completed, or how to progress safely from one week to the next. General fitness apps provide plans and demonstration videos, but they rarely look at the person actually doing the exercise. Applications that do analyse video often present their results with more certainty than a single camera can justify: they may judge squat depth from a front view, where depth cannot be seen, or report “perfect form” when the camera simply could not see the fault.")
    r.p("A further problem is access. Teenagers starting to train need technique-first guidance and adult supervision. Older adults need low-impact plans that build balance, and an interface that is comfortable to read. Beginners need short sessions and basic variations. Many people also do not want videos of themselves uploaded to a remote server. A useful solution must therefore be safe for different groups, easy to use, and private.")
    r.p("The problem addressed in this project is to design and build an accessible personal trainer that:")
    r.steps([
        "watches a person exercise through one ordinary camera, from an uploaded video, a single photo, or a live webcam;",
        "counts repetitions and measures joint angles and range of motion for every repetition;",
        "points out possible form issues, each with a reason and a short cue, but only where the camera can actually see them;",
        "says plainly when it cannot judge something, and explains why and how to film again;",
        "creates a safe, personalised weekly plan and tracks progress only from real, logged data; and",
        "runs offline on a standard laptop with 8 GB of RAM and no GPU, keeping all personal data on that laptop.",
    ])
    r.p("The project deliberately limits itself to what one camera can measure. It does not diagnose injuries, judge spine rounding, bracing, muscle activation or load, or analyse several people in one clip. These limits are part of the problem definition, not gaps in it: an honest “couldn't assess” is treated as a correct and required result.")

    r.h2("1.3 Objectives")
    r.p("The primary objective of this project is to design and develop an efficient and user-friendly personal fitness trainer that combines camera-based form analysis with safe, personalised training plans. The system should help people train with better technique and more confidence, without needing a coach to watch every session.")
    r.p("The first objective is to **detect possible form errors** in four common exercises, the squat, push-up, plank and lunge, from uploaded videos, photos and a live camera. Each finding must come with a reason the person can understand and a short cue they can act on during their next set, and it must be worded as a possible issue rather than a diagnosis.")
    r.p("The second objective is to **measure the movement accurately and transparently**. The system should find body landmarks, compute joint angles and alignment, analyse motion across frames, count repetitions reliably and report the range of motion of every repetition. Where two counting methods disagree, the count must be marked as approximate instead of being shown as exact.")
    r.p("The third objective is to **give clear visual feedback**. The results screen should play the person's own video with a skeleton overlay, live joint-angle readouts and a repetition timeline, all kept in exact step with the video, so that the person can see each finding at the moment it happened.")
    r.p("The fourth objective is to **personalise training safely**. From a short profile of age group, level, goal, equipment, weekly time and self-reported limitations, the system should build a weekly plan with exercises, sets, repetitions, rest periods and a schedule. Every exercise must pass a hard safety filter, the plan must be refused until the safety notice is accepted, and teenagers must confirm adult supervision.")
    r.p("The fifth objective is to **track progress honestly and suggest progression**. Progress summaries must be computed only from logged workouts and saved form checks, and progression suggestions, such as moving to a harder variation, must never be applied automatically. With no logged data, the system must say that it needs more data rather than inventing progress.")
    r.p("The sixth objective is to provide a complete **exercise library** covering strength, cardio and conditioning, flexibility and mobility, and balance, with warm-up and cool-down routines. Each entry should list its target muscles, starting position, steps, breathing, common mistakes, safety tips, and easier and harder variations.")
    r.p("Finally, an important objective of this project is to apply theoretical knowledge of computer vision, signal processing, software design and testing to a practical, real-world problem, and to evaluate the result honestly. The system should run on ordinary hardware, work without an internet connection, respect privacy by never storing video, and be accessible to older adults through readable text, strong contrast and large controls.")


def chapter2(r: Report):
    r.chapter(2, "Literature Survey")
    r.h2("2.1 Importance of Studying Existing Systems")
    r.p("Before developing FORMVISION AI, it was essential to study the existing research and systems in human pose estimation, repetition counting and exercise feedback. This study showed which techniques are mature enough to build on, what their known weaknesses are, and which design decisions would make the system both useful and honest. It also helped avoid repeating mistakes made by earlier systems, such as judging measurements that a single camera cannot support.")
    r.p("The survey covered three areas: the models that find body joints in images, the methods that turn joint positions into repetition counts and feedback, and the practical considerations of running such a system on ordinary hardware for people of different ages. The findings directly shaped the architecture described in the later chapters.")

    r.h2("2.2 Existing Technologies and Approaches")
    r.p("**1. Regression-based pose estimation.** DeepPose (Toshev and Szegedy, 2014) was one of the first deep-learning approaches to human pose estimation. It used a convolutional neural network to regress the coordinates of each joint directly from the image. It showed that deep networks could learn body structure, but direct regression was less precise than later methods.")
    r.p("**2. Heatmap-based pose estimation.** Later models predicted a heatmap for each joint, showing how likely each pixel is to contain that joint. Convolutional Pose Machines (Wei et al., 2016) and Stacked Hourglass networks (Newell et al., 2016) refined these heatmaps over several stages and greatly improved precision. HRNet (Sun et al., 2019) kept high-resolution features throughout the network and became a strong baseline for accurate keypoints.")
    r.p("**3. Multi-person pose estimation.** OpenPose (Cao et al., 2017) detected the joints of many people in one image using Part Affinity Fields, which link joints into skeletons. It made pose estimation widely known, but it usually needs a GPU to run in real time.")
    r.p("**4. On-device pose estimation.** BlazePose (Bazarevsky et al., 2020) was designed for phones and ordinary processors. A fast detector finds the person, and a tracker then follows a region of interest from frame to frame while predicting 33 landmarks, including the heels and toes. It is available through Google's MediaPipe framework (Lugaresi et al., 2019) as the Pose Landmarker task, which runs in real time on a CPU and reports a visibility score for each landmark.")
    r.p("**5. Three-dimensional pose.** Methods such as the baseline of Martinez et al. (2017) lift 2D keypoints into 3D. This is useful, but depth from a single camera is the least reliable part of the estimate, so measurements that depend on depth must be treated with caution.")
    r.p("**6. Repetition counting.** Repetitions can be counted by applying thresholds to a joint-angle signal, by finding peaks and valleys, by analysing the signal's periodicity, or with learned models such as RepNet (Dwibedi et al., 2020), which counts repeated actions in general videos.")
    r.p("**7. Exercise feedback.** Feedback systems follow one of three broad approaches, compared below.")
    r.table(["Approach", "How it works", "Strengths", "Weaknesses"], [
        ["Rule-based checks", "Measure joint angles at known moments of a repetition and compare them with thresholds", "Needs no training data; every decision can be explained; thresholds can be reviewed by a trainer", "Thresholds need tuning; covers only the faults someone wrote a rule for"],
        ["Learned classifiers", "Train a model on repetitions labelled correct or faulty", "Can learn subtle patterns", "Needs large, varied labelled data; hard to explain; may not transfer to new bodies or cameras"],
        ["Template comparison", "Align the movement with an expert recording, for example with dynamic time warping", "Simple idea; few labels needed", "Penalises normal differences in body proportions and style; needs a matching camera angle"],
    ], [1.3, 1.9, 1.6, 1.7])

    r.h2("2.3 Core Concepts and Technologies Studied")
    r.p("**Pose landmarks and visibility.** Each landmark from the pose model has an x and y position in the image and a visibility score between 0 and 1. A measurement is only trustworthy when the landmarks it uses are clearly visible, so every check in this project declares a minimum confidence and refuses to judge when it is not met.")
    r.p("**Joint angles.** The angle at a joint, such as the knee, is computed from three landmarks: hip, knee and ankle. Using the two-argument arctangent keeps the result accurate even when the limb is nearly straight. Angles are measured in pixels on the picture, so the frame's shape cannot distort them.")
    r.p("**Camera views.** One camera sees a flat picture. Squat depth and hip sag can only be measured side-on, while knee tracking can only be seen from the front. A practical system must therefore work out which view it is looking at and run only the checks that view supports.")
    r.p("**Signal smoothing.** Landmarks jitter from frame to frame. The Savitzky–Golay filter (Savitzky and Golay, 1964) fits a low-order polynomial in a sliding window and smooths the signal while keeping the depth of its peaks and valleys, which matters when measuring the lowest point of a squat.")
    r.p("**Usability measurement.** The System Usability Scale (Brooke, 1996) is a ten-question survey scored from 0 to 100, with 68 commonly used as the average benchmark (Sauro, 2011). It will be used to evaluate the user interface.")
    r.p("**Web technologies.** A Python core can serve a modern browser interface through a small HTTP API. Flask provides the API, React with TypeScript provides a typed interface, and an OpenAPI description of the API allows the interface's types to be generated automatically so that the two cannot drift apart.")

    r.h2("2.4 Limitations of Existing Systems")
    r.p("The analysis of existing approaches highlighted several challenges that affect how useful and trustworthy exercise feedback systems are:")
    r.bullets([
        "**Over-confident results.** Many tools report a score or “perfect form” even when the camera could not see the relevant body part or angle, which can mislead the user.",
        "**Measurements from the wrong view.** Depth and hip position are often judged from a front view, where one camera cannot measure them.",
        "**Dependence on a GPU or the cloud.** Accurate multi-person models need a graphics card, and many apps upload video to a server, which raises cost and privacy concerns.",
        "**Opaque decisions.** Learned classifiers rarely explain why a repetition was flagged, so the user cannot act on the feedback.",
        "**Little attention to different users.** Few systems adapt plans for teenagers, beginners and older adults, or design their interface for low vision.",
        "**No honest handling of bad footage.** Clips that are too short, edited, crowded or filmed from a poor angle are often analysed anyway, producing meaningless results.",
    ])

    r.h2("2.5 Proposed System and its Contribution")
    r.p("FORMVISION AI addresses these limitations with a design built around honesty, privacy and accessibility. It uses the MediaPipe Pose Landmarker because it runs in real time on a CPU, works offline, includes the foot landmarks needed for the heel-lift check, and reports a visibility score for every landmark.")
    r.p("For feedback, the system uses **transparent rule-based checks**. Labelled exercise-fault data for this project does not yet exist, every finding must come with a reason and a cue a person can act on, and thresholds stored in data files can be reviewed by a trainer and tuned on labelled clips without changing code. Each check declares the camera views it supports and its minimum landmark confidence, and the system refuses clips it cannot judge fairly.")
    r.p("The main contributions of the project are:")
    r.bullets([
        "A complete computer vision pipeline with quality gates that refuse unjudgeable clips with a clear reason.",
        "Repetition counting with two independent methods that must agree, and range of motion for every repetition.",
        "Twenty-two form checks for four exercises, each limited to the views where it can be measured.",
        "A synced form replay and a live webcam mode that judge both uploaded and live sets with the same pipeline.",
        "A rule-based planner with a hard safety filter, tested across about 15,000 profiles, and progression driven only by logged data.",
        "A fully offline, privacy-preserving system that runs on a standard laptop and is designed for users of all ages.",
    ])
