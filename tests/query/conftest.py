"""A tiny hand-made store, so these tests do not depend on the pipeline."""

import duckdb
import pytest

SCHEMA = """
CREATE TABLE patients(patient_id TEXT, name_id TEXT, address_id TEXT, ssn_id TEXT,
    licence_id TEXT, passport_id TEXT, birth_date DATE, death_date DATE, gender TEXT,
    race TEXT, ethnicity TEXT);
CREATE TABLE conditions(patient_id TEXT, encounter_id TEXT, start_date DATE, stop_date DATE,
    code TEXT, description TEXT, age_at_event INT);
CREATE TABLE medications(patient_id TEXT, encounter_id TEXT, payer_id TEXT, start_date DATE,
    stop_date DATE, code TEXT, description TEXT, generic_name TEXT, reason_code TEXT,
    age_at_event INT);
CREATE TABLE observations(patient_id TEXT, encounter_id TEXT, obs_date DATE, code TEXT,
    description TEXT, value_num DOUBLE, value_text TEXT, unit TEXT, age_at_event INT);
CREATE TABLE rejections(source_file TEXT, source_row BIGINT, patient_id TEXT, reason_code TEXT,
    action TEXT);
CREATE TABLE run_report(source_file TEXT, rows_in BIGINT, rows_kept BIGINT, rows_rejected BIGINT);
"""


class Store:
    def __init__(self, out_dir):
        self.out_dir = out_dir
        self.count = 0
        with duckdb.connect(str(out_dir / "clinical.duckdb")) as db:
            db.execute(SCHEMA)

    def add(self, how_many, **details):
        with duckdb.connect(str(self.out_dir / "clinical.duckdb")) as db:
            for _ in range(how_many):
                self.count += 1
                self._add_one(db, f"p{self.count}", **details)

    @staticmethod
    def _add_one(
        db, person, gender="F", diagnosis="44054006", drugs=(("metformin", "2015-01-10", 50),),
        labs=(("2015-06-01", 7.1),),
    ):  # fmt: skip
        db.execute(
            "INSERT INTO patients(patient_id, gender) VALUES (?, ?)", [person, gender]
        )
        if diagnosis:
            db.execute(
                "INSERT INTO conditions(patient_id, code, description) VALUES (?, ?, 'Named')",
                [person, diagnosis],
            )
        for name, start, age in drugs:
            db.execute(
                "INSERT INTO medications(patient_id, generic_name, start_date, age_at_event) "
                "VALUES (?, ?, ?, ?)",
                [person, name, start, age],
            )
        for day, value in labs:
            db.execute(
                "INSERT INTO observations(patient_id, code, description, obs_date, value_num, unit)"
                " VALUES (?, '4548-4', 'HbA1c', ?, ?, '%')",
                [person, day, value],
            )


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path)
