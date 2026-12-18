"""Read each figure's printed page number from the exported PDF, for the list-of-figures table."""

import json
import sys
from pathlib import Path

import fitz

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from part1 import FIGURE_PAGES, FIGURES  # noqa: E402

pdf = fitz.open(str(HERE.parent / "FORMVISION_AI_Project_Report.pdf"))
texts = [page.get_text() for page in pdf]
first = next(i for i, t in enumerate(texts) if "1.1 Domain Introduction" in t and "Regular physical activity" in t)
pages = {}
for fig in FIGURES:
    caption = fig.upper()
    found = [i for i, t in enumerate(texts) if caption in t.replace("\n", " ")]
    if found:
        pages[caption] = found[-1] - first + 1
FIGURE_PAGES.write_text(json.dumps(pages, indent=1), encoding="utf-8")
print(f"{len(pages)} of {len(FIGURES)} figures found:", pages)
