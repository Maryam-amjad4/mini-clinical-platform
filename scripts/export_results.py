"""Writes the totals shown on the public page. Holds no patient rows and no made-up IDs.

    uv run python scripts/export_results.py --out <folder>

The pipeline and the tests never read this file.
"""

import argparse
import json
from pathlib import Path

from clinical.api import read_report
from clinical.query import RESEARCH_QUESTION, Question, count_patients

# The research question, one condition at a time.
STEPS = [
    Question(),
    Question(diagnosis=RESEARCH_QUESTION.diagnosis),
    Question(
        diagnosis=RESEARCH_QUESTION.diagnosis,
        drug=RESEARCH_QUESTION.drug,
        min_age_at_first_drug=RESEARCH_QUESTION.min_age_at_first_drug,
    ),
    RESEARCH_QUESTION,
]

TARGET = Path(__file__).resolve().parents[1] / "web" / "public" / "results.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    result = count_patients(args.out, RESEARCH_QUESTION)
    # Each step passes the same guard as any other question, so it can be null.
    steps = [count_patients(args.out, step).count for step in STEPS]
    page = {
        "steps": steps,
        "answer": {
            "answered": result.answered,
            "count": result.count,
            "message": result.message,
        },
        "report": read_report(args.out),
    }
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(page, indent=2) + "\n")
    print(f"Wrote {TARGET.name}")


if __name__ == "__main__":
    main()
