import json

import duckdb
import pytest
from make_fixture import make_fixture

from clinical.ingest import load
from clinical.normalize import UNIT_FILE, generic_name, normalize


def test_reasons(tmp_path):
    expected = make_fixture(tmp_path)
    with duckdb.connect() as db:
        load(db, tmp_path)
        normalize(db)
        changes = {
            "UNIT_RELABELLED",
            "UNIT_CONVERTED",
            "UNLISTED_TEST",
            "AFTER_DEATH",
            "STOP_BEFORE_START",
        }
        actual = db.execute(
            "select source_file,source_row,reason_code,action from audit"
        ).fetchall()
        assert sorted(actual) == sorted(
            (f, n, c, "changed" if c in changes else "rejected")
            for (f, n), codes in expected.items()
            for c in codes
        )
        assert len({r[2] for r in actual}) == 14
        rules = json.loads(UNIT_FILE.read_text())
        a1c = next(r for r in rules["convert"] if r["code"] == "4548-4")
        assert db.execute(
            "select value_num from checked_observations where units=?", [a1c["from"]]
        ).fetchone()[0] == pytest.approx(6.54304)
        assert db.execute(
            "select unit,value_num from checked_observations where code='10834-0'"
        ).fetchone() == (rules["tests"]["10834-0"]["unit"], 3)
        assert (
            db.execute(
                "select count(*) from checked_observations where problem is null and units=?",
                [a1c["to"]],
            ).fetchone()[0]
            == 3
        )
        assert db.execute(
            "select finish from checked_conditions where ended<happened"
        ).fetchone() == (None,)
        drug = db.execute(
            "select description from checked_medications limit 1"
        ).fetchone()[0]
        assert generic_name(drug) == "metformin / sitagliptin"


@pytest.mark.parametrize(
    "table,field",
    [
        ("medications", "BASE_COST"),
        ("medications", "TOTALCOST"),
        ("medications", "PAYER_COVERAGE"),
        ("patients", "HEALTHCARE_EXPENSES"),
        ("patients", "HEALTHCARE_COVERAGE"),
    ],
)
def test_cost_is_part_of_original_row(tmp_path, table, field):
    import csv

    make_fixture(tmp_path)
    path = tmp_path / f"{table}.csv"
    with path.open() as stream:
        records = list(csv.DictReader(stream))
    with path.open("a", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writerow({**records[0], field: "12.50"})
        writer.writerow({**records[0], field: "12.50"})
    with duckdb.connect() as db:
        load(db, tmp_path)
        normalize(db)
        result = db.execute(
            f"""select problem from checked_{table}
            where source_row>? order by source_row""",
            [len(records) + 1],
        ).fetchall()
        assert result == [
            ("CONFLICTING_PATIENT" if table == "patients" else None,),
            ("DUPLICATE_ROW",),
        ]
