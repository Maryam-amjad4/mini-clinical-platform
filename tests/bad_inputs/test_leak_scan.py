"""A scanner that never finds anything proves nothing, so plant leaks and look for them."""

import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from clinical.bad_inputs import process

SCRIPT = Path(__file__).parents[2] / "scripts" / "leak_scan.py"


def scan(folder):
    command = [
        sys.executable,
        str(SCRIPT),
        "--data",
        folder / "raw",
        "--out",
        folder / "out",
    ]
    return subprocess.run(command, check=False, capture_output=True, text=True)


def test_clean_output_passes(tmp_path):
    process(tmp_path / "run")
    result = scan(tmp_path / "run")
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    "leak",
    [
        "person-3",
        "000-00-0003",
        "seen by Testname3 today",
        "lives at 3 Invented Road now",
    ],
)
def test_planted_leak_is_found_but_not_repeated(tmp_path, leak):
    out = process(tmp_path / "run")
    with duckdb.connect(str(out / "clinical.duckdb")) as db:
        db.execute("UPDATE conditions SET description = ?", [leak])
    result = scan(tmp_path / "run")
    assert result.returncode == 1
    assert leak not in result.stdout


def test_leftover_raw_copy_is_found(tmp_path):
    out = process(tmp_path / "run")
    (out / "private" / "raw.duckdb").write_bytes(b"x")
    assert scan(tmp_path / "run").returncode == 1


def test_missing_store_is_not_reported_as_clean(tmp_path):
    process(tmp_path / "run")
    (tmp_path / "run" / "out" / "clinical.duckdb").unlink()
    assert scan(tmp_path / "run").returncode == 2
