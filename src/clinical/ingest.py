from pathlib import Path

import duckdb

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


class InputError(Exception):
    """Safe to show at the command line."""


def load(db, data_dir: Path):
    for table, fields in HEADERS.items():
        path = data_dir / f"{table}.csv"
        if not path.is_file():
            raise InputError(f"Missing {table}.csv")
        try:
            # Keep empty fields distinct from literal strings and preserve CSV order.
            db.execute(
                f"""
                CREATE TEMP TABLE raw_{table} AS
                SELECT '{table}.csv' AS source_file, row_number() OVER () + 1 AS source_row, *
                FROM read_csv(?, header=true, all_varchar=true, parallel=false, null_padding=true,
                              delim=',', quote='"', escape='"', allow_quoted_nulls=false)
            """,
                [str(path)],
            )
            cols = [
                x[0]
                for x in db.execute(f"select * from raw_{table} limit 0").description
            ]
        except duckdb.Error:
            raise InputError(f"Cannot read {table}.csv") from None
        for field in fields:
            if field not in cols[2:]:
                raise InputError(f"Missing column {field} in {table}.csv")
