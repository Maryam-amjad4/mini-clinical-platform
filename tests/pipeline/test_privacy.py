import os
import secrets

import duckdb
from make_fixture import make_fixture

from clinical.ingest import load
from clinical.normalize import normalize
from clinical.privacy import get_key, offset, publish, token


def test_key(tmp_path, monkeypatch):
    monkeypatch.delenv("CLINICAL_KEY", raising=False)
    key = get_key(tmp_path)
    assert key == get_key(tmp_path)
    if os.name != "nt":
        assert (tmp_path / "private" / "key").stat().st_mode & 0o777 == 0o600
    raw = secrets.token_hex()
    assert (
        len(
            {
                token(key, label, raw)
                for label in (
                    "patient",
                    "ssn",
                    "name",
                    "address",
                    "encounter",
                    "licence",
                    "passport",
                    "payer",
                )
            }
        )
        == 8
    )
    assert 1 <= abs(offset(key, raw)) <= 365


def test_shift(tmp_path):
    make_fixture(tmp_path)
    with duckdb.connect() as db:
        load(db, tmp_path)
        normalize(db)
        publish(db, secrets.token_bytes(32))
        assert db.execute("""
            select distinct m.age_at_event,o.age_at_event,obs_date-start_date
            from medications m join observations o using(patient_id)
        """).fetchall() == [(17, 18, 1)]
        assert (
            db.execute("""select count(*) from patients join medications using(patient_id)
              where birth_date is null and age_at_event=90""").fetchone()[0]
            == 1
        )
        assert (
            db.execute("""select count(*) from patients p join identities using(patient_id)
              join registry using(person) where birth_date-born<>delta or delta=0
              or abs(delta)>365 or death_date-died<>delta""").fetchone()[0]
            == 0
        )


def test_eligibility_survives_shifting_and_key_changes(tmp_path):
    import csv

    from clinical.privacy import token

    make_fixture(tmp_path)
    # Give the first patient an adult start for this independent positive case.
    path = tmp_path / "patients.csv"
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    rows[0]["BIRTHDATE"] = "1990-03-01"
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    for _ in range(2):
        key = secrets.token_bytes(32)
        with duckdb.connect() as db:
            load(db, tmp_path)
            normalize(db)
            eligible = db.execute("""
                with first_start as (
                    select person,min(happened) as started
                    from checked_medications where problem is null
                    and description ilike '%metformin%' group by person
                )
                select distinct f.person from first_start f
                join registry p using(person)
                join checked_conditions c using(person)
                join checked_observations o using(person)
                where c.problem is null and c.code='44054006'
                and o.problem is null and o.code='4548-4' and o.value_num>5.7
                and o.happened>started and started>=p.born+interval '18 years'
            """).fetchall()
            expected = {token(key, "patient", person) for (person,) in eligible}
            assert bool(expected)
            publish(db, key)
            actual = db.execute("""
                with first_start as (
                    select patient_id, min(start_date) as started,
                           arg_min(age_at_event,start_date) as start_age
                    from medications where generic_name like '%metformin%' group by patient_id
                )
                select distinct patient_id from first_start
                join conditions c using(patient_id) join observations o using(patient_id)
                where c.code='44054006' and o.code='4548-4' and o.value_num>5.7
                and obs_date>started and start_age>=18
            """).fetchall()
            assert bool({row[0] for row in actual} == expected)
