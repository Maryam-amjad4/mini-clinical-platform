import csv
import json

import duckdb
import pytest
from make_fixture import make_fixture

from clinical import normalize
from clinical.pipeline import run


def read_rows(folder, table):
    with (folder / f"{table}.csv").open(newline="") as stream:
        return list(csv.DictReader(stream))


def write_rows(folder, table, rows):
    with (folder / f"{table}.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def clean(folder):
    out = folder / "out"
    run(folder, out)
    return duckdb.connect(str(out / "clinical.duckdb"), read_only=True)


@pytest.mark.parametrize("table", ["conditions", "medications"])
def test_stop_changes_never_drop_events(tmp_path, table):
    make_fixture(tmp_path)
    event = read_rows(tmp_path, table)[0]
    suffix = event["START"][10:]
    stops = ["2022-02-30", "2999-03-01", "1900-01-01", "2021-12-31"]
    write_rows(tmp_path, table, [dict(event, STOP=day + suffix) for day in stops])
    with clean(tmp_path) as db:
        assert db.execute(
            """select rows_in,rows_kept,rows_rejected from run_report
            where source_file=?""",
            [table + ".csv"],
        ).fetchone() == (4, 4, 0)
        assert db.execute(
            """select source_row,reason_code,action from rejections
            where source_file=? order by source_row""",
            [table + ".csv"],
        ).fetchall() == [
            (2, "IMPOSSIBLE_DATE", "changed"),
            (4, "STOP_BEFORE_START", "changed"),
            (5, "STOP_BEFORE_START", "changed"),
        ]
        # Both dates shift by the same offset, including a planned stop.
        assert db.execute(
            f"""select count(stop_date),max(stop_date-start_date)
            = cast(? as date)-cast(? as date) from {table}""",
            [stops[1], event["START"][:10]],
        ).fetchone() == (1, True)


def test_bad_metformin_stop_preserves_eligibility(tmp_path):
    make_fixture(tmp_path)
    people = read_rows(tmp_path, "patients")
    people[0]["BIRTHDATE"] = "1990-03-01"
    write_rows(tmp_path, "patients", people)
    drug = read_rows(tmp_path, "medications")[0]
    drug["STOP"] = "2022-02-30T00:00:00Z"
    write_rows(tmp_path, "medications", [drug])
    with clean(tmp_path) as db:
        assert db.execute("""
            with first_use as (
                select * from medications where generic_name ilike '%metformin%'
                qualify row_number() over(partition by patient_id order by start_date)=1
            )
            select exists (
                select 1 from first_use m
                join conditions c using(patient_id)
                join observations o using(patient_id)
                join rejections r using(patient_id)
                where m.age_at_event>=18 and m.stop_date is null
                  and c.code='44054006' and o.code='4548-4'
                  and o.value_num>5.7 and o.obs_date>m.start_date
                  and r.source_file='medications.csv' and r.source_row=2
                  and r.reason_code='IMPOSSIBLE_DATE' and r.action='changed'
            )
        """).fetchone() == (True,)


def test_codes_override_shared_description_and_reload(tmp_path, monkeypatch):
    make_fixture(tmp_path)
    drug = read_rows(tmp_path, "medications")[0]
    names = json.loads(normalize.DRUG_FILE.read_text())["by_code"]
    rows = [dict(drug, CODE=code) for code in names]
    rows.append(dict(drug, CODE="local"))
    write_rows(tmp_path, "medications", rows)
    with clean(tmp_path) as db:
        assert db.execute("select count(*) from medications").fetchone()[0] == len(rows)
        assert dict(
            db.execute("select code,generic_name from medications").fetchall()
        ) == {**names, "local": "metformin / sitagliptin"}
    override = tmp_path / "drug_names.json"
    override.write_text(json.dumps({"by_code": {"local": "updated name"}}))
    monkeypatch.setattr(normalize, "DRUG_FILE", override)
    with clean(tmp_path) as db:
        assert db.execute(
            "select generic_name from medications where code='local'"
        ).fetchone() == ("updated name",)


def test_short_rows_follow_required_field_rules(tmp_path):
    make_fixture(tmp_path)
    event = read_rows(tmp_path, "conditions")[0]
    path = tmp_path / "conditions.csv"
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(event.keys())
        writer.writerow(list(event.values())[:-1])
        writer.writerow(list(event.values())[:-2])
    with clean(tmp_path) as db:
        assert db.execute("select description from conditions").fetchall() == [(None,)]
        assert db.execute("""select source_row,reason_code,action from rejections
            where source_file='conditions.csv'""").fetchall() == [
            (3, "MISSING_REQUIRED", "rejected")
        ]


def test_type_is_trimmed_and_case_insensitive(tmp_path):
    make_fixture(tmp_path)
    lab = read_rows(tmp_path, "observations")[0]
    write_rows(
        tmp_path,
        "observations",
        [
            dict(lab, TYPE=" NuMeRiC "),
            dict(lab, TYPE=" TeXT ", VALUE="normal", UNITS="other"),
            dict(lab, TYPE=" NUMERIC ", VALUE="invalid"),
        ],
    )
    with clean(tmp_path) as db:
        assert db.execute("""select value_num,value_text from observations
            order by value_num nulls last""").fetchall() == [
            (6, None),
            (None, "normal"),
        ]
        assert db.execute("""select source_row,reason_code,action from rejections
            where source_file='observations.csv'""").fetchall() == [
            (4, "BAD_NUMBER", "rejected")
        ]
