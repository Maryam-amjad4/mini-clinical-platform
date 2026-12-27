"""Second opinion on the research question.

Counts from the raw CSV files with plain Python. The count shares no code with the
pipeline, so the same mistake is unlikely to appear in both. Run by the data owner only.

    uv run python scripts/verify_answer.py --data <folder> --out <folder>
"""

import argparse
import csv
import sys
from datetime import date
from pathlib import Path

from clinical.query import RESEARCH_QUESTION, count_patients


def read(folder: Path, name: str):
    with open(folder / name, newline="", encoding="utf-8-sig") as file:
        yield from csv.DictReader(file)


def as_date(text: str) -> date | None:
    try:
        return date.fromisoformat(text.strip()[:10])
    except ValueError:
        return None


def full_years(born: date, on: date) -> int:
    return on.year - born.year - ((on.month, on.day) < (born.month, born.day))


def hba1c_percent(row: dict) -> float | None:
    try:
        value = float(row["VALUE"])
    except ValueError:
        return None
    unit = row["UNITS"].strip()
    if unit == "mmol/mol":
        value = 0.09148 * value + 2.152
    elif unit != "%":
        return None
    return value if 2 <= value <= 20 else None


def expected_count(folder: Path) -> int:
    today = date.today()
    born = {r["Id"]: as_date(r["BIRTHDATE"]) for r in read(folder, "patients.csv")}

    def usable(patient: str, day: date | None) -> bool:
        birth = born.get(patient)
        return bool(birth and day and birth <= day <= today)

    diabetic = {
        r["PATIENT"]
        for r in read(folder, "conditions.csv")
        if r["CODE"] == "44054006" and usable(r["PATIENT"], as_date(r["START"]))
    }
    first: dict[str, date] = {}
    for row in read(folder, "medications.csv"):
        day = as_date(row["START"])
        if "metformin" in row["DESCRIPTION"].lower() and usable(row["PATIENT"], day):
            first[row["PATIENT"]] = min(day, first.get(row["PATIENT"], day))

    adults = {
        p
        for p, day in first.items()
        if p in diabetic and full_years(born[p], day) >= 18
    }
    matched = set()
    for row in read(folder, "observations.csv"):
        if row["CODE"] != "4548-4" or row["PATIENT"] not in adults:
            continue
        day, value = as_date(row["DATE"]), hba1c_percent(row)
        if not usable(row["PATIENT"], day) or value is None:
            continue
        if value > 5.7 and day > first[row["PATIENT"]]:
            matched.add(row["PATIENT"])
    return len(matched)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    expected = expected_count(args.data)
    platform = count_patients(args.out, RESEARCH_QUESTION)
    print(
        f"Raw files: {expected if expected >= 10 else 'under 10, so it should be refused'}"
    )
    print(f"Platform:  {platform.count if platform.answered else 'refused'}")
    agrees = platform.count == expected if expected >= 10 else not platform.answered
    print("MATCH" if agrees else "NO MATCH")
    return 0 if agrees else 1


if __name__ == "__main__":
    sys.exit(main())
