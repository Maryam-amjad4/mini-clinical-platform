from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from .ingest import HEADERS, InputError, load
from .normalize import normalize
from .privacy import get_key, publish


def report(db):
    db.execute("""create table run_report(source_file varchar,rows_in bigint,
                   rows_kept bigint,rows_rejected bigint)""")
    for table in HEADERS:
        db.execute(f"""
            insert into run_report select '{table}.csv',
            (select count(*) from raw_{table}),
            (select count(*) from {table}),
            (select count(*) from rejections where source_file='{table}.csv' and action='rejected')
        """)
    if db.execute(
        "select count(*) from run_report where rows_in<>rows_kept+rows_rejected"
    ).fetchone()[0]:
        raise InputError("Row counts do not balance")


def build(data_dir, work, key):
    # Keep raw tables in memory and confine any disk spills to the private workspace.
    with duckdb.connect(config={"temp_directory": str(work / "spill")}) as db:
        load(db, data_dir)
        normalize(db)
        target = str(work / "clinical.duckdb").replace("'", "''")
        db.execute(f"attach '{target}' as clean")
        db.execute("use clean")
        publish(db, key)
        report(db)
        db.execute("checkpoint clean")


def run(data_dir: Path, out_dir: Path) -> None:
    try:
        out_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        with TemporaryDirectory(dir=out_dir) as folder:
            work = Path(folder)
            build(data_dir, work, get_key(out_dir))
            store = work / "clinical.duckdb"
            store.chmod(0o600)
            store.replace(out_dir / store.name)
    except (OSError, duckdb.Error, ValueError):
        raise InputError(
            "Pipeline failed while reading or writing clinical data"
        ) from None
