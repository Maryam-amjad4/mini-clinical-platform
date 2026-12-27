import json
from pathlib import Path

from .ingest import HEADERS, InputError

DRUG_FILE = Path(__file__).with_name("drug_names.json")
UNIT_FILE = Path(__file__).with_name("units.json")


def load_drug_names(db):
    try:
        names = json.loads(DRUG_FILE.read_text(encoding="utf-8"))["by_code"]
        if (
            not isinstance(names, dict)
            or not names
            or not all(
                isinstance(name, str) and name.strip() for name in names.values()
            )
        ):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError):
        raise InputError("Cannot load drug names from drug_names.json") from None
    db.execute(
        """
        create temp table drug_names as
        select unnest(?::varchar[]) as drug_code, unnest(?::varchar[]) as name
    """,
        [list(names), list(names.values())],
    )


def generic_name(description):
    """Clean a description only when the catalog has no entry for its code."""
    import re

    parts = re.split(r"\s*(?:/|\+|\band\b)\s*", description.lower())
    names = set()
    for part in parts:
        part = re.sub(
            r"\[[^]]*\]|\d+(?:\.\d+)?\s*(?:mcg|mg|ml|units?|g|%|hr)?", " ", part
        )
        part = re.sub(
            r"\b(?:extended|delayed|immediate|sustained|release|xr|er|sr|xl|oral|film|coated|tablets?|capsules?|solution|injection|injectable|suspension|cream|ml|mg|hcl)\b",
            " ",
            part,
        )
        name = " ".join(part.replace(" - ", " ").strip("- ").split())
        if name:
            names.add(name)
    return " / ".join(sorted(names))


def deduplicate(db, table):
    # Include timestamps and unused columns so distinct events never collapse.
    fields = db.execute(f"select * from raw_{table} limit 0").description[2:]
    columns = ", ".join('"' + field[0].replace('"', '""') + '"' for field in fields)
    db.execute(f"""
        create temp table unique_{table} as
        select *, row_number() over (
            partition by {columns} order by source_row
        ) > 1 as repeated from raw_{table}
    """)


def log(db, table, changes):
    db.execute(f"""
        insert into audit
        select source_file,source_row,person,problem,'rejected'
        from checked_{table} where problem is not null
    """)
    for reason, predicate in changes.items():
        db.execute(f"""
            insert into audit
            select source_file,source_row,person,'{reason}','changed'
            from checked_{table} where problem is null and ({predicate})
        """)


def day(field):
    return f"try_strptime(left({field},10),'%Y-%m-%d')::date"


def patients(db):
    db.execute(f"""
        create temp table checked_patients as
        with parsed as (
            select *, Id as person, {day("birthdate")} as born, {day("deathdate")} as died,
                count(*) filter(where not repeated) over(partition by Id)>1 as conflict
            from unique_patients
        )
        select *, case
            when repeated then 'DUPLICATE_ROW'
            when conflict and not blank(person) then 'CONFLICTING_PATIENT'
            when blank(person) or blank(birthdate) then 'MISSING_REQUIRED'
            when born is null or born>today() or
                (not blank(deathdate) and (died is null or died<born or died>today()))
            then 'IMPOSSIBLE_DATE' end as problem
        from parsed
    """)
    log(db, "patients", {})
    db.execute("""
        create temp view registry as
        select person, born, died, conflict from checked_patients
        where problem is null or problem='CONFLICTING_PATIENT'
        qualify row_number() over(partition by person order by source_row)=1
    """)


def events(db, table):
    lab = table == "observations"
    start = '"DATE"' if lab else '"START"'
    stop = "NULL::varchar" if lab else '"STOP"'
    extra = "or blank(value)" if lab else ""
    db.execute(f"""
        create temp view parsed_{table} as
        with parsed as (
            select e.*, patient as person, p.born, p.died, p.conflict,
                   {day(start)} as happened, {day(stop)} as ended
            from unique_{table} e left join registry p on patient=p.person
        )
        select *, case
            when repeated then 'DUPLICATE_ROW'
            when conflict then 'CONFLICTING_PATIENT'
            when born is null and not blank(person) then 'UNKNOWN_PATIENT'
            when blank(person) or blank({start}) or blank(code) {extra} then 'MISSING_REQUIRED'
            when happened is null or happened<born or happened>today()
            then 'IMPOSSIBLE_DATE' end as invalid
        from parsed
    """)
    changes = {"AFTER_DEATH": "happened>died or (ended>died and ended<=today())"}
    if lab:
        observations(db)
        log_unit_changes(db)
    else:
        db.execute(f"""
            create temp table checked_{table} as
            select *, invalid as problem, case when ended>=happened then ended end as finish
            from parsed_{table}
        """)
        changes["IMPOSSIBLE_DATE"] = 'not blank("STOP") and ended is null'
        changes["STOP_BEFORE_START"] = "ended<happened"
    log(db, table, changes)


def load_units(db):
    try:
        rules = json.loads(UNIT_FILE.read_text(encoding="utf-8"))
        tables = {
            "listed": (
                "test varchar primary key, target varchar not null",
                [(code, item["unit"]) for code, item in rules["tests"].items()],
            ),
            "aliases": (
                "label varchar primary key, replacement varchar",
                list(rules["same_unit"].items()),
            ),
            "labels": (
                "test varchar, label varchar, replacement varchar, upper_bound double, primary key(test,label)",
                [
                    (r["code"], r["from"], r["to"], r.get("only_if_value_below"))
                    for r in rules["relabel"]
                ],
            ),
            "conversions": (
                "test varchar, label varchar, replacement varchar, factor double, bias double, lower_bound double, primary key(test,label)",
                [
                    (
                        r["code"],
                        r["from"],
                        r["to"],
                        r["multiply"],
                        r["add"],
                        r.get("only_if_value_at_least"),
                    )
                    for r in rules["convert"]
                ],
            ),
        }
        if not tables["listed"][1]:
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise InputError("Cannot load unit rules from units.json") from None
    for table, (schema, rows) in tables.items():
        db.execute(f"create temp table {table}({schema})")
        if rows:
            params = ",".join("?" for _ in rows[0])
            db.executemany(f"insert into {table} values ({params})", rows)


def observations(db):
    load_units(db)
    # Keep each match separately. A conversion may leave its label unchanged.
    db.execute("""
        create temp table checked_observations as
        with numbers as (
            select *, lower(trim(type))='text' as is_text,
                case when lower(trim(type))='numeric' then try_cast(value as double) end as num
            from parsed_observations
        ), matched as (
            select n.*, t.target, a.replacement as alias_unit,
                   r.replacement as corrected, c.replacement as converted,
                   case when c.test is null then num else num*c.factor+c.bias end as value_num,
                   case when is_text then value end as value_text,
                   case when is_text or t.test is null then units
                        else coalesce(c.replacement,r.replacement,a.replacement,trim(units)) end as unit
            from numbers n
            left join listed t on not is_text and n.code=t.test
            left join aliases a on not is_text and trim(units)=a.label
            left join labels r on n.code=r.test and not is_text
                and coalesce(a.replacement,trim(units))=r.label
                and (r.upper_bound is null or num<r.upper_bound)
            left join conversions c on n.code=c.test and not is_text
                and coalesce(r.replacement,a.replacement,trim(units))=c.label
                and (c.lower_bound is null or num>=c.lower_bound)
        )
        select *, coalesce(invalid,case
            when not is_text and (num is null or not isfinite(num)) then 'BAD_NUMBER'
            when target is not null and (blank(unit) or unit<>target) then 'UNKNOWN_UNIT'
            when code='4548-4' and value_num not between 2 and 20 then 'IMPLAUSIBLE_VALUE'
            when is_text and length(value)>200 then 'LONG_TEXT' end) as problem
        from matched
    """)


def log_unit_changes(db):
    # Preserve earlier changes even if the final unit or value check rejects the row.
    db.execute("""
        insert into audit
        select source_file,source_row,person,reason,'changed'
        from (
            select source_file,source_row,person,unnest([
                case when alias_unit is not null then 'UNIT_RELABELLED' end,
                case when corrected is not null then 'UNIT_RELABELLED' end,
                case when converted is not null then 'UNIT_CONVERTED' end,
                case when target is null then 'UNLISTED_TEST' end
            ]) as reason
            from checked_observations
            where invalid is null and not is_text and isfinite(num)
        ) where reason is not null
    """)


def normalize(db):
    db.execute("create temp macro blank(v) as (coalesce(trim(v),'')='')")
    db.execute("""create temp table audit(source_file varchar,source_row bigint,
               person varchar, reason_code varchar, action varchar)""")
    load_drug_names(db)
    for table in HEADERS:
        deduplicate(db, table)
        if table == "patients":
            patients(db)
        else:
            events(db, table)
