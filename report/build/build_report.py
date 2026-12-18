"""Build the FORMVISION AI project report in the NHCE mini project format.

Run:  python report/build/build_report.py
Then Word updates the contents page and exports a PDF (see update_and_export.ps1).
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from docbuilder import Report  # noqa: E402
from part1 import abstract, acknowledgement, certificate, chapter1, chapter2, contents, cover  # noqa: E402
from part2 import chapter3, chapter4  # noqa: E402
from part3 import chapter5, chapter6, chapter7  # noqa: E402

ROOT = HERE.parents[1]
ASSETS = HERE / "assets"
OUT = ROOT / "report" / "FORMVISION_AI_Project_Report.docx"
RESULTS = Path(r"C:\Users\bhuva\.claude\projects\C--Coding-Projects-FORMVISION-AI\a85150d6-906c-44f5-b1ca-f466eec7b743\tool-results")
SCREENS = ROOT / "data" / "qa" / "frontend"
LOGO = Path(r"C:\Users\bhuva\AppData\Local\Temp\claude\s\148364429261\scratchpad\nhce_logo.png")

DIAGRAMS = {
    "fig3_1_use_case.png": "mcp-1a59c906-04da-521d-bda7-7f71b9f9e01c-blob-1797409421129-vr8yio.png",
    "fig4_1_architecture.png": "mcp-1a59c906-04da-521d-bda7-7f71b9f9e01c-blob-1797402996291-v2b9uq.png",
    "fig4_2_cv_pipeline.png": "mcp-1a59c906-04da-521d-bda7-7f71b9f9e01c-blob-1797403060074-4zbtwb.png",
    "fig4_3_job_states.png": "mcp-1a59c906-04da-521d-bda7-7f71b9f9e01c-blob-1797408816434-68x01o.png",
    "fig4_4_live_sequence.png": "mcp-1a59c906-04da-521d-bda7-7f71b9f9e01c-blob-1797403117046-pv4dlh.png",
    "fig4_5_plan_generation.png": "mcp-1a59c906-04da-521d-bda7-7f71b9f9e01c-blob-1797403161299-yb855r.png",
    "fig4_6_database.png": "mcp-1a59c906-04da-521d-bda7-7f71b9f9e01c-blob-1797403206137-30el12.png",
}
SCREENSHOTS = {
    "fig7_1_today.png": "desktop-03-today.png",
    "fig7_2_plan.png": "desktop-04-plan.png",
    "fig7_3_check.png": "desktop-07-check.png",
    "fig7_4_results.png": "desktop-09-results.png",
    "fig7_5_oblique.png": "desktop-17-oblique.png",
    "fig7_6_refused.png": "desktop-16-refused.png",
    "fig7_8_progress.png": "desktop-13-progress.png",
}
LIVE_FRAME = RESULTS / "mcp-Claude_Browser-blob-1797356631965-aqsb3w.jpg"


def gather_assets():
    ASSETS.mkdir(parents=True, exist_ok=True)
    shutil.copy(LOGO, ASSETS / "nhce_logo.png")
    for name, source in DIAGRAMS.items():
        shutil.copy(RESULTS / source, ASSETS / name)
    for name, source in SCREENSHOTS.items():
        shutil.copy(SCREENS / source, ASSETS / name)
    # The live check stage, cropped from a browser capture of the live screen.
    with Image.open(LIVE_FRAME) as frame:
        frame.crop((36, 84, 746, 484)).convert("RGB").save(ASSETS / "fig7_7_live.png")


def chapter8(r: Report):
    r.chapter(8, "Conclusion")
    r.p("The development of FORMVISION AI demonstrates that useful, honest feedback on exercise technique is possible with one ordinary camera, on a standard laptop, with no cloud service and no stored video. The project set out to help people who train without a coach to understand their technique, count their repetitions accurately and progress safely, and it delivers a complete working system for that purpose.")
    r.p("The system combines a computer vision engine with a personal trainer. The engine finds 33 body landmarks in every frame, repairs and smooths them, refuses clips that cannot be judged fairly, and judges squats, push-ups, planks and lunges with 22 rule-based checks. It counts repetitions with two methods that must agree and measures the range of motion of every repetition. Its feedback is shown on the person's own video, with a synced skeleton, joint-angle readouts and a repetition timeline. A live mode gives the same judgement while the person exercises in front of a webcam, with a short tip after each repetition and without recording anything.")
    r.p("Around the engine sit a 46-exercise library with warm-up and cool-down routines, a rule-based plan generator whose hard safety filter has been tested across about 15,000 profiles, progress tracking computed only from logged data, and a web interface designed to be readable and usable by older adults as well as younger users.")
    r.p("The most important design decision was **honesty about what one camera can see**. Checks run only from the view where they can be measured, clips that cannot be judged are refused with a reason, an all-clear means \u201cno issues among the checks this angle allows\u201d rather than \u201cperfect form\u201d, and a repetition count that the two methods disagree on is marked as approximate. Thresholds and wording live in data files, so a trainer can review them and labelled clips can tune them without changing code.")
    r.p("The project is well tested, with 241 Python tests and 55 frontend unit tests, and its repetition counting has been confirmed on real side-view footage. Its main open question is the accuracy of form-fault detection, which still has to be measured on labelled clips; the evaluation tool and filming plan for this are ready. Until those results exist, every finding is presented as a possible issue, a prompt to look closer rather than a verdict.")
    r.p("Overall, FORMVISION AI provides a practical, private and accessible way to bring technique feedback and safe, personalised training to anyone with a laptop and a camera. With further validation and the enhancements described in the next chapter, it has the potential to become a reliable everyday training companion.")


def chapter9(r: Report):
    r.chapter(9, "Future Enhancements")
    r.p("The system developed in this project provides a strong foundation for camera-based training feedback. Several enhancements would make it more accurate, more widely usable and more useful over time.")
    r.p("The most important enhancement is **validation on labelled clips**. Every form check should be tuned on one set of clips and then tested once on a separate, held-out set from several people of different ages and body types, with precision and recall reported for each check. Checks that do not reach their targets would be removed or demoted. The angle error of the pose model should also be measured against a reference tool such as Kinovea, and each check's borderline band kept wider than that error.")
    r.p("Uploaded videos could **skip the walk to and from the phone** automatically, as live mode already does, so that people do not need to trim their clips before uploading. **Live mode on phones** could be added through a secure local connection, since phone browsers only allow camera access over a secure address.")
    r.p("The library already contains 46 exercises, and adding form analysis for more of them, such as the hip hinge and rows, now needs no change to the pipeline: one exercise module, one rule file and one line in the registry. Spoken guidance could be offered in more languages, including Indian regional languages, to widen access.")
    r.p("For use beyond a single laptop, the system would need **user accounts and secure connections**, so that profiles cannot be seen by others on the same network. A formal usability study with the System Usability Scale, especially with older adults, would guide further improvements to the interface.")
    r.p("Finally, the exercise library, the planning rules and the exercise figures should be reviewed by a qualified trainer, and the thresholds should be calibrated with that review, so that the guidance reflects expert practice as well as measured evidence.")


def chapter10(r: Report):
    r.chapter(10, "References")
    references = [
        "Bazarevsky, V., Grishchenko, I., Raveendran, K., Zhu, T., Zhang, F. and Grundmann, M. (2020). 'BlazePose: On-device Real-time Body Pose Tracking'. arXiv:2006.10204.",
        "Lugaresi, C. et al. (2019). 'MediaPipe: A Framework for Building Perception Pipelines'. arXiv:1906.08172.",
        "Cao, Z., Simon, T., Wei, S.-E. and Sheikh, Y. (2017). 'Realtime Multi-Person 2D Pose Estimation using Part Affinity Fields'. Proceedings of CVPR 2017.",
        "Toshev, A. and Szegedy, C. (2014). 'DeepPose: Human Pose Estimation via Deep Neural Networks'. Proceedings of CVPR 2014.",
        "Wei, S.-E., Ramakrishna, V., Kanade, T. and Sheikh, Y. (2016). 'Convolutional Pose Machines'. Proceedings of CVPR 2016.",
        "Newell, A., Yang, K. and Deng, J. (2016). 'Stacked Hourglass Networks for Human Pose Estimation'. Proceedings of ECCV 2016.",
        "Sun, K., Xiao, B., Liu, D. and Wang, J. (2019). 'Deep High-Resolution Representation Learning for Human Pose Estimation'. Proceedings of CVPR 2019.",
        "Martinez, J., Hossain, R., Romero, J. and Little, J. J. (2017). 'A Simple yet Effective Baseline for 3D Human Pose Estimation'. Proceedings of ICCV 2017.",
        "Dwibedi, D., Aytar, Y., Tompson, J., Sermanet, P. and Zisserman, A. (2020). 'Counting Out Time: Class Agnostic Video Repetition Counting in the Wild'. Proceedings of CVPR 2020.",
        "Savitzky, A. and Golay, M. J. E. (1964). 'Smoothing and Differentiation of Data by Simplified Least Squares Procedures'. Analytical Chemistry, 36(8), 1627-1639.",
        "Brooke, J. (1996). 'SUS: A Quick and Dirty Usability Scale'. In Usability Evaluation in Industry. Taylor & Francis.",
        "Sauro, J. (2011). A Practical Guide to the System Usability Scale. Measuring Usability LLC.",
        "World Health Organization (2020). WHO Guidelines on Physical Activity and Sedentary Behaviour. Geneva: WHO.",
        "Google. MediaPipe Pose Landmarker (Tasks API) documentation. Google AI for Developers.",
        "Kinovea: open-source video annotation and motion analysis software for sport.",
        "Pallets Projects. Flask documentation. React and TypeScript official documentation.",
    ]
    for ref in references:
        r.bullets([ref])


def build() -> Path:
    gather_assets()
    r = Report(ASSETS)
    cover(r)
    certificate(r)
    abstract(r)
    acknowledgement(r)
    contents(r)
    chapter1(r)
    chapter2(r)
    chapter3(r)
    chapter4(r)
    chapter5(r)
    chapter6(r)
    chapter7(r)
    chapter8(r)
    chapter9(r)
    chapter10(r)
    r.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
