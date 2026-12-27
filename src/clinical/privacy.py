import hmac
import os
import secrets
from pathlib import Path

from .ingest import InputError


def get_key(out: Path):
    env = os.getenv("CLINICAL_KEY")
    if env:
        return env.encode()
    private = out / "private"
    private.mkdir(mode=0o700, exist_ok=True, parents=True)
    path = private / "key"
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        # Windows does not report owner-only permissions this way.
        shared = os.name != "nt" and path.stat().st_mode & 0o077
        if path.is_symlink() or shared:
            raise InputError("Unsafe key permissions")
    else:
        with os.fdopen(fd, "wb") as stream:
            stream.write(secrets.token_hex(32).encode())
    key = path.read_bytes()
    if not key:
        raise InputError("Empty key")
    return key


def token(key, label, value):
    message = (label + "\0" + value).encode()
    return hmac.digest(key, message, "sha256").hex()[:32]


def offset(key, person):
    n = int(token(key, "shift", person), 16) % 730
    return n - 365 if n < 365 else n - 364


def map_values(db, name, query, transform, result_type="varchar"):
    # Only distinct identifiers and drug labels cross into Python.
    values = [
        row[0] for row in db.execute(query).fetchall() if row[0] and row[0].strip()
    ]
    db.execute(f"create temp table {name}(original varchar, masked {result_type})")
    for start in range(0, len(values), 50000):
        batch = values[start : start + 50000]
        db.execute(
            f"insert into {name} select unnest(?::varchar[]),unnest(?::{result_type}[])",
            [batch, [transform(v) for v in batch]],
        )


def prepare(db, key):
    from .normalize import generic_name

    patients = "select person from registry union select person from audit"
    sources = {
        "patient": patients,
        "encounter": """select encounter from checked_conditions union
            select encounter from checked_medications union select encounter from checked_observations""",
        "payer": "select distinct payer from checked_medications",
        "name": "select distinct concat_ws(' ',prefix,first,last,suffix,maiden) from checked_patients",
        **{
            label: f"select distinct {field} from checked_patients"
            for label, field in (
                ("address", "address"),
                ("ssn", "ssn"),
                ("licence", "drivers"),
                ("passport", "passport"),
            )
        },
    }
    for label, query in sources.items():
        map_values(
            db, "map_" + label, query, lambda v, label=label: token(key, label, v)
        )
    map_values(db, "shifts", patients, lambda v: offset(key, v), "integer")
    map_values(
        db,
        "drugs",
        """select distinct description from checked_medications
           anti join drug_names on code=drug_code""",
        generic_name,
    )
    db.execute("""
        create temp macro years_at(b,event_day) as
            least(90,date_part('year',age(event_day,b)))::integer;
        create temp table identities as
            select original as person,p.masked as patient_id,s.masked as delta
            from map_patient p join shifts s using(original);
        create temp view visits as
            select original as encounter, masked as encounter_id from map_encounter;
    """)


def write_patients(db):
    db.execute("""
        create table patients as
        select patient_id,
            n.masked as name_id,
            a.masked as address_id, s.masked as ssn_id,
            l.masked as licence_id, p.masked as passport_id,
            case when years_at(born,coalesce(died,today()))<90 then born+delta end as birth_date,
            died+delta as death_date,gender,race,ethnicity
        from checked_patients join identities using(person)
        left join map_name n on n.original=concat_ws(' ',prefix,first,last,suffix,maiden)
        left join map_address a on a.original=address
        left join map_ssn s on s.original=ssn
        left join map_licence l on l.original=drivers
        left join map_passport p on p.original=passport
        where problem is null order by source_row
    """)


def write_events(db):
    fields = {
        "conditions": "happened+delta as start_date,finish+delta as stop_date,code,description",
        "medications": """p.masked as payer_id,happened+delta as start_date,
                        finish+delta as stop_date,code,description,coalesce(n.name,d.masked) as generic_name,
                        reasoncode as reason_code""",
        "observations": "happened+delta as obs_date,code,description,value_num,value_text,unit",
    }
    for table, columns in fields.items():
        joins = (
            """left join map_payer p on p.original=payer
                   left join drug_names n on n.drug_code=code
                   left join drugs d on d.original=description"""
            if table == "medications"
            else ""
        )
        db.execute(f"""
            create table {table} as
            select patient_id,encounter_id,{columns},years_at(born,happened) as age_at_event
            from checked_{table} join identities using(person)
            left join visits using(encounter) {joins}
            where problem is null order by source_row
        """)


def publish(db, key):
    prepare(db, key)
    write_patients(db)
    write_events(db)
    db.execute("""
        create table rejections as
        select source_file,source_row,patient_id,reason_code,action
        from audit left join identities using(person)
        order by source_file,source_row,reason_code
    """)
