"""Feeds the pipeline and the query service bad inputs and shows how each one is handled.

Everything here runs on a small invented dataset in a temporary folder.
"""

import csv
import json
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

import duckdb
from fastapi.testclient import TestClient

from clinical.api import create_app
from clinical.guard import Guard
from clinical.ingest import InputError
from clinical.pipeline import run as run_pipeline
from clinical.query import open_store

HEADERS = {
    "patients.csv": "Id,BIRTHDATE,DEATHDATE,SSN,DRIVERS,PASSPORT,PREFIX,FIRST,LAST,SUFFIX,MAIDEN,"
    "MARITAL,RACE,ETHNICITY,GENDER,BIRTHPLACE,ADDRESS,CITY,STATE,COUNTY,ZIP,LAT,LON,"
    "HEALTHCARE_EXPENSES,HEALTHCARE_COVERAGE",
    "conditions.csv": "START,STOP,PATIENT,ENCOUNTER,CODE,DESCRIPTION",
    "medications.csv": "START,STOP,PATIENT,PAYER,ENCOUNTER,CODE,DESCRIPTION,BASE_COST,"
    "PAYER_COVERAGE,DISPENSES,TOTALCOST,REASONCODE,REASONDESCRIPTION",
    "observations.csv": "DATE,PATIENT,ENCOUNTER,CODE,DESCRIPTION,VALUE,UNITS,TYPE",
}


@dataclass(frozen=True)
class Check:
    name: str
    sent: str
    tried: str
    response: str
    passed: bool


def lab(
    patient: str, value: str, unit: str = "%", date: str = "2015-06-01T09:00:00Z"
) -> dict:
    return {
        "DATE": date, "PATIENT": patient, "ENCOUNTER": f"visit-{patient}", "CODE": "4548-4",
        "DESCRIPTION": "Hemoglobin A1c", "VALUE": value, "UNITS": unit, "TYPE": "numeric",
    }  # fmt: skip


def invented_dataset() -> dict[str, list[dict]]:
    """40 people, 24 of them on metformin. Four of those were only tested on their start day."""
    data: dict[str, list[dict]] = {name: [] for name in HEADERS}
    for n in range(40):
        person, start = f"person-{n}", "2015-01-10"
        data["patients.csv"].append({
            "Id": person, "BIRTHDATE": f"{1950 + n}-03-04", "SSN": f"000-00-{n:04}",
            "FIRST": f"Testname{n}", "LAST": f"Testfamily{n}", "ADDRESS": f"{n} Invented Road",
            "GENDER": "F" if n % 2 else "M", "RACE": "other", "ETHNICITY": "nonhispanic",
        })  # fmt: skip
        if n >= 24:
            continue
        data["conditions.csv"].append({
            "START": start, "PATIENT": person, "ENCOUNTER": f"visit-{person}",
            "CODE": "44054006", "DESCRIPTION": "Diabetes",
        })  # fmt: skip
        data["medications.csv"].append({
            "START": f"{start}T08:00:00Z", "PATIENT": person, "PAYER": "payer-1",
            "ENCOUNTER": f"visit-{person}", "CODE": "860975",
            "DESCRIPTION": "24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet",
        })  # fmt: skip
        day = "2015-06-01" if n < 20 else start
        data["observations.csv"].append(lab(person, "7.1", date=f"{day}T09:00:00Z"))
    return data


def write_dataset(data: dict[str, list[dict]], folder: Path) -> None:
    folder.mkdir(parents=True)
    for name, rows in data.items():
        with open(folder / name, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, HEADERS[name].split(","), restval="")
            writer.writeheader()
            writer.writerows(rows)


def process(folder: Path, change: Callable[[dict], None] | None = None) -> Path:
    """Run the pipeline on the invented data after making one change to it."""
    data = invented_dataset()
    if change:
        change(data)
    write_dataset(data, folder / "raw")
    run_pipeline(folder / "raw", folder / "out")
    return folder / "out"


def logged(out: Path, source_file: str) -> list[tuple[str, str]]:
    with open_store(out) as db:
        return db.execute(
            "SELECT reason_code, action FROM rejections WHERE source_file = ?",
            [source_file],
        ).fetchall()


def wrong_unit(folder: Path) -> Check:
    # 53 mmol/mol is the same result as 7.0%. Read as a percentage it would be nonsense.
    out = process(
        folder,
        lambda d: d["observations.csv"].append(lab("person-0", "53", "mmol/mol")),
    )
    with open_store(out) as db:
        found = db.execute(
            "SELECT count(*) FROM observations WHERE unit = '%' AND round(value_num, 1) = 7.0"
        ).fetchone()[0]
    ok = found == 1 and ("UNIT_CONVERTED", "changed") in logged(out, "observations.csv")
    return Check(
        "Lab result in another unit",
        "53 mmol/mol",
        "HbA1c of 53 mmol/mol instead of a percentage",
        "Converted to 7.0% and logged as UNIT_CONVERTED"
        if ok
        else "Not converted correctly",
        ok,
    )


def rejected_row(
    folder: Path, name: str, sent: str, tried: str, file: str, row: dict, reason: str
) -> Check:
    out = process(folder, lambda d: d[file].append(row))
    ok = logged(out, file) == [(reason, "rejected")]
    return Check(
        name,
        sent,
        tried,
        f"Row rejected and logged as {reason}" if ok else "Row not rejected",
        ok,
    )


def missing_column(folder: Path) -> Check:
    write_dataset(invented_dataset(), folder / "raw")
    observations = folder / "raw" / "observations.csv"
    observations.write_text(observations.read_text().replace("VALUE", "RESULT", 1))
    try:
        run_pipeline(folder / "raw", folder / "out")
        stopped = False
    except InputError:
        stopped = True
    ok = stopped and not (folder / "out" / "clinical.duckdb").exists()
    return Check(
        "File with a missing column",
        "VALUE column gone",
        "observations.csv without its VALUE column",
        "Run stopped with a clear error, no store written"
        if ok
        else "Run was not stopped",
        ok,
    )


def ask(client: TestClient, **filters) -> tuple[int, dict]:
    response = client.post("/api/count", json=filters)
    return response.status_code, response.json()


def single_patient_query(folder: Path) -> Check:
    def add_rare_diagnosis(data: dict) -> None:
        row = {
            **data["conditions.csv"][0],
            "CODE": "99999",
            "DESCRIPTION": "Rare condition",
        }
        data["conditions.csv"].append(row)

    client = TestClient(create_app(process(folder, add_rare_diagnosis)))
    _, one = ask(client, diagnosis="99999")
    _, nobody = ask(client, diagnosis="00000")
    ok = not one["answered"] and one == nobody
    return Check(
        "Query aimed at one patient",
        "Diagnosis 99999",
        "Count of a diagnosis that only one person has",
        "Refused, with the same reply as a diagnosis nobody has"
        if ok
        else "Count was exposed",
        ok,
    )


def comparing_answers(folder: Path) -> Check:
    out = process(folder)
    client = TestClient(create_app(out))
    base = {
        "diagnosis": "44054006", "drug": "metformin", "lab_code": "4548-4",
        "lab_comparison": ">", "lab_value": 5.7,
    }  # fmt: skip
    _, first = ask(client, **base, lab_timing="later_day")
    _, second = ask(client, **base, lab_timing="same_day_or_later")
    reasons = [
        r for _, r in Guard(out / "private" / "query_history.sqlite").decisions()
    ]
    ok = (
        first["answered"]
        and not second["answered"]
        and reasons == ["released", "too_close_to_earlier_answer"]
    )
    return Check(
        "Two queries compared to expose a few people",
        "24 minus 20",
        "The same count twice, the second time including same-day tests",
        "First answered, second refused because the gap is under 10 people"
        if ok
        else "Both were answered",
        ok,
    )


def injected_sql(folder: Path) -> Check:
    client = TestClient(create_app(process(folder)))
    _, reply = ask(client, drug="x') OR 1=1 --")
    status, extra = ask(client, patient_id="person-0")
    ok = not reply["answered"] and status == 422 and "person-0" not in json.dumps(extra)
    return Check(
        "SQL and a patient ID sent to the API",
        "x') OR 1=1 --",
        "SQL code typed as a drug name, then a request with a patient_id field",
        "SQL treated as plain text and refused. Patient ID field not accepted"
        if ok
        else "The API accepted an unsafe request",
        ok,
    )


def leaves_no_trace(folder: Path) -> Check:
    """A bad row can carry identity too, so the log must not repeat what it held."""
    row = lab("Jane Realname 000-11-2222", "7.1")
    out = process(folder, lambda d: d["observations.csv"].append(row))
    with duckdb.connect(str(out / "clinical.duckdb"), read_only=True) as db:
        text = str(db.execute("SELECT * FROM rejections").fetchall())
    ok = "UNKNOWN_PATIENT" in text and "Realname" not in text and "2222" not in text
    return Check(
        "Name and SSN typed into the patient ID column",
        "Jane Realname 000-11-2222",
        "A lab row whose patient ID is a name and a social security number",
        "Row rejected, and the log holds a made-up ID only"
        if ok
        else "The log repeated the text",
        ok,
    )


def all_checks() -> dict[str, Callable[[Path], Check]]:
    return {
        "wrong_unit": wrong_unit,
        "unknown_unit": lambda f: rejected_row(
            f, "Lab result in an unknown unit", "7.1 mg/dL",
            "HbA1c of 7.1 mg/dL, which is not an HbA1c unit",
            "observations.csv", lab("person-0", "7.1", "mg/dL"), "UNKNOWN_UNIT"),
        "impossible_date": lambda f: rejected_row(
            f, "Impossible date", "30 Feb 2015", "A lab test on 30 February 2015",
            "observations.csv", lab("person-0", "7.1", date="2015-02-30T09:00:00Z"),
            "IMPOSSIBLE_DATE"),
        "unknown_patient": lambda f: rejected_row(
            f, "Unknown patient", "Patient: nobody", "A lab test for someone not in patients.csv",
            "observations.csv", lab("nobody", "7.1"), "UNKNOWN_PATIENT"),
        "leaves_no_trace": leaves_no_trace,
        "missing_column": missing_column,
        "single_patient_query": single_patient_query,
        "comparing_answers": comparing_answers,
        "injected_sql": injected_sql,
    }  # fmt: skip


def run(out_dir: Path) -> int:
    results = []
    with tempfile.TemporaryDirectory() as temp:
        for key, check in all_checks().items():
            result = check(Path(temp) / key)
            results.append(result)
            print(f"{'PASS' if result.passed else 'FAIL'}  {result.name}")
            print(f"      Tried:    {result.tried}")
            print(f"      Response: {result.response}\n")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "bad_inputs.json").write_text(
        json.dumps([asdict(r) for r in results], indent=2)
    )
    print(f"{sum(r.passed for r in results)} of {len(results)} handled correctly")
    return 0 if all(r.passed for r in results) else 1
