"""Looks for original names, addresses and ID numbers in everything the pipeline wrote.

    uv run python scripts/leak_scan.py --data <folder> --out <folder>

Prints where a leak was found and what kind it is, never the leaked value.
"""

import argparse
import csv
import re
import sys
from pathlib import Path

import duckdb

ID_COLUMNS = {
    "patients.csv": ["Id", "SSN", "DRIVERS", "PASSPORT"],
    "conditions.csv": ["ENCOUNTER"],
    "medications.csv": ["ENCOUNTER", "PAYER"],
    "observations.csv": ["ENCOUNTER"],
}
TEXT_COLUMNS = [
    "FIRST",
    "LAST",
    "MAIDEN",
    "ADDRESS",
    "BIRTHPLACE",
    "CITY",
    "COUNTY",
    "ZIP",
]
# The key and query history are private by design and are never served or shared.
PRIVATE_FILES = {"key", "query_history.sqlite"}
WORD = re.compile(r"[\w'-]+")


def raw_identifiers(folder: Path) -> tuple[set[str], set[str]]:
    ids, texts = set(), set()
    for name, columns in ID_COLUMNS.items():
        with open(folder / name, newline="", encoding="utf-8-sig") as file:
            for row in csv.DictReader(file):
                ids.update(row[c].strip().lower() for c in columns)
                if name == "patients.csv":
                    texts.update(row[c].strip().lower() for c in TEXT_COLUMNS)
    # Very short values such as "Li" would match ordinary words.
    return {i for i in ids if len(i) > 3}, {t for t in texts if len(t) > 3}


class Scanner:
    def __init__(self, ids: set[str], texts: set[str]):
        self.ids, self.texts = ids, texts
        self.single_words = {t for t in ids | texts if WORD.fullmatch(t)}
        self.phrases = [t for t in ids | texts if not WORD.fullmatch(t)]

    def kind(self, value: str) -> str | None:
        value = value.strip().lower()
        if value in self.ids:
            return "ID number"
        if value in self.texts:
            return "name or address"
        if any(word in self.single_words for word in WORD.findall(value)):
            return "ID or name inside text"
        # Phrases such as street addresses only need checking where there is a space.
        if " " in value and any(phrase in value for phrase in self.phrases):
            return "address inside text"
        return None


def scan_store(store: Path, scanner: Scanner) -> list[str]:
    leaks = []
    with duckdb.connect(str(store), read_only=True) as db:
        columns = db.execute(
            "SELECT table_name, column_name FROM information_schema.columns "
            "WHERE data_type = 'VARCHAR'"
        ).fetchall()
        for table, column in columns:
            values = db.execute(
                f'SELECT DISTINCT "{column}" FROM "{table}" WHERE "{column}" IS NOT NULL'
            ).fetchall()
            kinds = {scanner.kind(value) for (value,) in values} - {None}
            leaks += [f"{table}.{column}: {kind}" for kind in sorted(kinds)]
    return leaks


def scan_files(out_dir: Path, scanner: Scanner) -> list[str]:
    leaks = []
    for path in sorted(p for p in out_dir.rglob("*") if p.is_file()):
        place = str(path.relative_to(out_dir))
        if place == "clinical.duckdb":
            leaks += scan_store(path, scanner)
        elif path.parent.name == "private":
            if path.name not in PRIVATE_FILES:
                leaks.append(f"{place}: unexpected private file")
        elif path.suffix in {".json", ".txt", ".log", ".md", ".csv"}:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            kinds = {scanner.kind(line) for line in lines} - {None}
            leaks += [f"{place}: {kind}" for kind in sorted(kinds)]
        else:
            leaks.append(f"{place}: unexpected file")
    return leaks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    if not (args.out / "clinical.duckdb").is_file():
        print("No clean store found, so nothing was checked. Run the pipeline first.")
        return 2
    ids, texts = raw_identifiers(args.data)
    leaks = scan_files(args.out, Scanner(ids, texts))
    print(
        f"Checked output against {len(ids):,} ID numbers and {len(texts):,} names and places"
    )
    for leak in leaks:
        print(f"LEAK  {leak}")
    print("No leaks found" if not leaks else f"{len(leaks)} leaks found")
    return 1 if leaks else 0


if __name__ == "__main__":
    sys.exit(main())
