import csv
import secrets
import sys

import duckdb
import pytest
from make_fixture import HEADERS, make_fixture

from clinical import cli, pipeline


def snapshot(out):
    with duckdb.connect(str(out / "clinical.duckdb"), read_only=True) as db:
        tables = {r[0] for r in db.execute("show tables").fetchall()}
        assert tables == set(HEADERS) | {"run_report", "rejections"}
        return {
            t: db.execute(f"select * from {t} order by all").fetchall() for t in tables
        }


def test_runs(tmp_path, monkeypatch):
    data, out = tmp_path / "data", tmp_path / "out"
    make_fixture(data)
    monkeypatch.setenv("CLINICAL_KEY", secrets.token_hex())
    pipeline.run(data, out)
    original = snapshot(out)
    assert len(original["run_report"]) == 4
    for file, total, kept, rejected in original["run_report"]:
        with (data / file).open() as stream:
            assert total == len(list(csv.DictReader(stream)))
        assert kept == len(original[file[:-4]])
        assert total == kept + rejected
    pipeline.run(data, out)
    assert snapshot(out) == original
    monkeypatch.setenv("CLINICAL_KEY", secrets.token_hex())
    pipeline.run(data, out)
    other = snapshot(out)
    for table in HEADERS:
        assert {r[0] for r in original[table]}.isdisjoint(r[0] for r in other[table])
        if table != "patients":
            assert sorted(r[-1] for r in original[table]) == sorted(
                r[-1] for r in other[table]
            )
    assert other["run_report"] == original["run_report"]
    assert [p.name for p in out.iterdir()] == ["clinical.duckdb"]


def sensitive(data):
    for file in data.glob("*.csv"):
        with file.open() as stream:
            for row in csv.DictReader(stream):
                for key, value in row.items():
                    if (
                        key
                        in (
                            "Id",
                            "FIRST",
                            "LAST",
                            "ADDRESS",
                            "SSN",
                            "PASSPORT",
                            "DRIVERS",
                            "PATIENT",
                            "PAYER",
                            "ENCOUNTER",
                        )
                        and value
                    ):
                        yield value
                    if (
                        key in ("BIRTHDATE", "DEATHDATE", "START", "STOP", "DATE")
                        and value
                    ):
                        yield value[:10]


def test_no_leaks(tmp_path, monkeypatch, capsys, caplog):
    data, out = tmp_path / "data", tmp_path / "out"
    make_fixture(data)
    # A shifted date may legitimately equal another event's day. Choose a
    # deterministic separation for this scan, independently of the shift tests.
    from clinical.privacy import offset

    with (data / "patients.csv").open() as stream:
        people = [row["Id"] for row in csv.DictReader(stream)]
    key = secrets.token_hex()
    while any(abs(offset(key.encode(), p)) < 100 for p in people[:3]):
        key = secrets.token_hex()
    monkeypatch.setenv("CLINICAL_KEY", key)
    monkeypatch.setattr(
        sys, "argv", ["clinical", "run", "--data", str(data), "--out", str(out)]
    )
    assert cli.main() == 0
    result = snapshot(out)
    cells = "\n".join(str(v) for rows in result.values() for row in rows for v in row)
    raw = (out / "clinical.duckdb").read_bytes()
    secrets_in_input = set(sensitive(data))
    (data / "conditions.csv").unlink()
    assert cli.main() == 2
    stdout, stderr = capsys.readouterr()
    assert stderr == "Missing conditions.csv\n"
    assert not any(
        v in cells + stdout + stderr + caplog.text or v.encode() in raw
        for v in secrets_in_input
    )
    assert snapshot(out) == result


def test_failed_build(tmp_path, monkeypatch):
    data, out = tmp_path / "data", tmp_path / "out"
    make_fixture(data)
    monkeypatch.setenv("CLINICAL_KEY", secrets.token_hex())

    def fail(db):
        assert db.execute("select count(*) from raw_patients").fetchone()[0] > 0
        raise duckdb.Error(next(sensitive(data)))

    monkeypatch.setattr(pipeline, "report", fail)
    with pytest.raises(
        pipeline.InputError,
        match="^Pipeline failed while reading or writing clinical data$",
    ):
        pipeline.run(data, out)
    assert not list(out.iterdir())
