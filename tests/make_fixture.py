import csv
import json
from pathlib import Path
from uuid import uuid4

HEADERS = {
    "patients": [
        "Id",
        "BIRTHDATE",
        "DEATHDATE",
        "SSN",
        "DRIVERS",
        "PASSPORT",
        "PREFIX",
        "FIRST",
        "LAST",
        "SUFFIX",
        "MAIDEN",
        "MARITAL",
        "RACE",
        "ETHNICITY",
        "GENDER",
        "BIRTHPLACE",
        "ADDRESS",
        "CITY",
        "STATE",
        "COUNTY",
        "ZIP",
        "LAT",
        "LON",
        "HEALTHCARE_EXPENSES",
        "HEALTHCARE_COVERAGE",
    ],
    "conditions": ["START", "STOP", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION"],
    "medications": [
        "START",
        "STOP",
        "PATIENT",
        "PAYER",
        "ENCOUNTER",
        "CODE",
        "DESCRIPTION",
        "BASE_COST",
        "PAYER_COVERAGE",
        "DISPENSES",
        "TOTALCOST",
        "REASONCODE",
        "REASONDESCRIPTION",
    ],
    "observations": [
        "DATE",
        "PATIENT",
        "ENCOUNTER",
        "CODE",
        "DESCRIPTION",
        "VALUE",
        "UNITS",
        "TYPE",
    ],
}


def make_fixture(folder: Path):
    folder.mkdir(exist_ok=True, parents=True)
    rows = {name: [] for name in HEADERS}
    expected = {}

    def add(table, row, *codes):
        rows[table].append(row)
        for code in codes:
            expected.setdefault((table + ".csv", len(rows[table]) + 1), set()).add(code)

    people = [uuid4().hex for _ in range(44)]
    for i, person in enumerate(people):
        row = {
            "Id": person,
            "BIRTHDATE": "2004-03-01",
            "FIRST": f"Invented{i}",
            "LAST": "ExampleSurname",
            "ADDRESS": f"Imaginary Road {i}",
            "SSN": person,
            "DRIVERS": person,
            "PASSPORT": person,
            "GENDER": "F",
        }
        if i == 1:
            row["DEATHDATE"] = "2020-01-01"
        if i == 2:
            row["BIRTHDATE"] = "1910-01-01"
        if i == 43:
            add("patients", row, "CONFLICTING_PATIENT")
            add("patients", dict(row, FIRST="Another"), "CONFLICTING_PATIENT")
        else:
            add("patients", row)

    encounter = uuid4().hex
    base = {"PATIENT": people[0], "ENCOUNTER": encounter}
    condition = dict(base, START="2022-01-01", CODE="44054006", DESCRIPTION="Diabetes")

    def cond(*codes, **kw):
        add("conditions", dict(condition, **kw), *codes)

    cond()
    cond("DUPLICATE_ROW")
    cond("IMPOSSIBLE_DATE", START="2022-02-30")
    cond("IMPOSSIBLE_DATE", START="1901-05-12")
    cond("IMPOSSIBLE_DATE", START="2999-05-12")
    cond("UNKNOWN_PATIENT", PATIENT=uuid4().hex)
    cond("CONFLICTING_PATIENT", PATIENT=people[-1])
    cond("MISSING_REQUIRED", CODE=" ")
    cond("AFTER_DEATH", "STOP_BEFORE_START", PATIENT=people[1], STOP="2021-12-31")
    for i in (0, 2):
        add(
            "medications",
            dict(
                base,
                PATIENT=people[i],
                PAYER=encounter,
                START="2022-02-28T23:59:59Z",
                CODE="860975",
                DESCRIPTION="Sitagliptin 50 MG / METFORMIN 500 MG Extended Release Oral Tablet",
            ),
        )
    rules = json.loads(
        (Path(__file__).resolve().parents[1] / "src/clinical/units.json").read_text()
    )
    a1c = next(r for r in rules["convert"] if r["code"] == "4548-4")
    globulin = next(r for r in rules["relabel"] if r["code"] == "10834-0")
    lab = dict(
        base,
        DATE="2022-03-01T00:00:00Z",
        CODE="4548-4",
        VALUE="6",
        UNITS=a1c["to"],
        TYPE="numeric",
        DESCRIPTION="HbA1c",
    )

    def obs(*codes, **kw):
        add("observations", dict(lab, **kw), *codes)

    obs()
    obs(VALUE="7")
    obs(DATE="2022-03-01T02:00:00Z")
    obs("UNIT_CONVERTED", VALUE="48", UNITS=a1c["from"])
    obs(
        "UNIT_RELABELLED",
        CODE="10834-0",
        DESCRIPTION="Globulin",
        VALUE="3",
        UNITS=globulin["from"],
    )
    obs("UNKNOWN_UNIT", UNITS="mg")
    obs("UNKNOWN_UNIT", UNITS="")
    obs(
        "UNLISTED_TEST",
        CODE="local-result",
        UNITS=" local ",
        DESCRIPTION="Local result",
    )
    obs("IMPLAUSIBLE_VALUE", VALUE="21")
    obs("BAD_NUMBER", VALUE="invalid")
    obs("BAD_NUMBER", VALUE="NaN")
    obs("MISSING_REQUIRED", VALUE="")
    obs("LONG_TEXT", TYPE="text", VALUE="x" * 201, UNITS="", CODE="note")
    obs(TYPE="text", VALUE="normal", UNITS="", CODE="note")
    for table, fields in HEADERS.items():
        with (folder / f"{table}.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows[table])
    return expected


if __name__ == "__main__":
    import sys

    make_fixture(Path(sys.argv[1]))
