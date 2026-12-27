import duckdb
import pytest
from make_fixture import make_fixture

from clinical.ingest import InputError, load


def test_load(tmp_path):
    make_fixture(tmp_path)
    with duckdb.connect() as db:
        load(db, tmp_path)
        assert db.execute("select count(*) from raw_patients").fetchone()[0] >= 40
        assert db.execute(
            "select source_file,source_row,typeof(value) from raw_observations order by source_row limit 1"
        ).fetchone() == ("observations.csv", 2, "VARCHAR")


def test_errors(tmp_path):
    with duckdb.connect() as db:
        with pytest.raises(InputError, match="^Missing patients.csv$"):
            load(db, tmp_path)
        make_fixture(tmp_path)
        path = tmp_path / "patients.csv"
        path.write_text(path.read_text().replace("BIRTHDATE", "private"))
        with pytest.raises(
            InputError, match="^Missing column BIRTHDATE in patients.csv$"
        ):
            load(db, tmp_path)
