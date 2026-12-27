import json
import math

import duckdb
import pytest

from clinical import normalize
from clinical.ingest import InputError

RULES = json.loads(normalize.UNIT_FILE.read_text(encoding="utf-8"))


def evaluate(rows):
    with duckdb.connect() as db:
        db.execute("""
            create temp macro blank(v) as (coalesce(trim(v),'')='');
            create temp table parsed_observations(
                source_row integer, code varchar, units varchar, value varchar, type varchar,
                invalid varchar, source_file varchar,person varchar
            );
            create temp table audit(source_file varchar,source_row integer,
                person varchar, reason_code varchar,action varchar)
        """)
        db.executemany(
            "insert into parsed_observations values (?,?,?,?,?,null,'observations.csv',null)",
            [
                (i, code, unit, str(value), kind)
                for i, (code, unit, value, kind) in enumerate(rows, 2)
            ],
        )
        normalize.observations(db)
        normalize.log_unit_changes(db)
        normalize.log(db, "observations", {})
        results = db.execute("""select unit,value_num,value_text,problem from checked_observations
                            order by source_row""").fetchall()
        logs = db.execute(
            "select source_row,reason_code,action from audit order by all"
        ).fetchall()
        return results, logs


@pytest.mark.parametrize("rule", RULES["relabel"], ids=lambda rule: rule["code"])
def test_relabel(rule):
    limit = rule.get("only_if_value_below")
    value = math.nextafter(limit, -math.inf) if limit is not None else 5
    rows = [(rule["code"], " " + rule["from"] + " ", value, "numeric")]
    if limit is not None:
        rows.append((rule["code"], rule["from"], limit, "numeric"))
    results, logs = evaluate(rows)
    expected = [(rule["to"], value, None, None)]
    audit = [(2, "UNIT_RELABELLED", "changed")]
    if limit is not None:
        expected.append((rule["from"], limit, None, "UNKNOWN_UNIT"))
        audit.append((3, "UNKNOWN_UNIT", "rejected"))
    assert results == expected
    assert logs == audit


@pytest.mark.parametrize("rule", RULES["convert"], ids=lambda rule: rule["code"])
def test_convert(rule):
    threshold = rule.get("only_if_value_at_least")
    value = threshold if threshold is not None else 48
    rows = [(rule["code"], " " + rule["from"] + " ", value, "numeric")]
    expected = [
        (rule["to"], pytest.approx(value * rule["multiply"] + rule["add"]), None, None)
    ]
    if threshold is not None:
        below = math.nextafter(threshold, -math.inf)
        rows.append((rule["code"], rule["from"], below, "numeric"))
        expected.append((rule["from"], below, None, None))
    results, logs = evaluate(rows)
    assert results == expected
    assert logs == [(2, "UNIT_CONVERTED", "changed")]


def test_catalog_and_aliases():
    rows = [
        (code, " " + item["unit"] + " ", 6, "numeric")
        for code, item in RULES["tests"].items()
    ]
    first_alias = len(rows) + 2
    expected = [(item["unit"], 6, None, None) for item in RULES["tests"].values()]
    for label, target in RULES["same_unit"].items():
        code = next(k for k, v in RULES["tests"].items() if v["unit"] == target)
        rows.append((code, " " + label + " ", 6, "numeric"))
        expected.append((target, 6, None, None))
    results, logs = evaluate(rows)
    assert results == expected
    assert logs == [
        (i, "UNIT_RELABELLED", "changed") for i in range(first_alias, len(rows) + 2)
    ]


def test_blank_unlisted_and_text():
    code = next(iter(RULES["tests"]))
    alias = next(iter(RULES["same_unit"]))
    rows = [
        (code, None, 5, "numeric"),
        (code, "   ", 5, "numeric"),
        ("local", " custom ", 8, "numeric"),
        ("local", None, 4, "numeric"),
        ("local", alias, 7, "numeric"),
        (code, " " + alias + " ", "positive", "text"),
        ("local", None, "normal", "text"),
    ]
    results, logs = evaluate(rows)
    assert [r[3] for r in results[:2]] == ["UNKNOWN_UNIT"] * 2
    assert results[2:] == [
        (" custom ", 8, None, None),
        (None, 4, None, None),
        (alias, 7, None, None),
        (" " + alias + " ", None, "positive", None),
        (None, None, "normal", None),
    ]
    assert logs == [
        (2, "UNKNOWN_UNIT", "rejected"),
        (3, "UNKNOWN_UNIT", "rejected"),
        (4, "UNLISTED_TEST", "changed"),
        (5, "UNLISTED_TEST", "changed"),
        (6, "UNIT_RELABELLED", "changed"),
        (6, "UNLISTED_TEST", "changed"),
    ]


def test_runtime_chain(tmp_path, monkeypatch):
    path = tmp_path / "units.json"
    monkeypatch.setattr(normalize, "UNIT_FILE", path)
    with pytest.raises(InputError, match="units.json"):
        evaluate([("local", "first", 4, "numeric")])
    rules = {
        "tests": {"local": {"unit": "final"}},
        "same_unit": {"first": "second"},
        "relabel": [{"code": "local", "from": "second", "to": "third"}],
        "convert": [
            {"code": "local", "from": "third", "to": "final", "multiply": 3, "add": 1}
        ],
    }
    path.write_text(json.dumps(rules))
    results, logs = evaluate([("local", "first", 4, "numeric")])
    assert results == [("final", 13, None, None)]
    assert logs == [
        (2, "UNIT_CONVERTED", "changed"),
        (2, "UNIT_RELABELLED", "changed"),
        (2, "UNIT_RELABELLED", "changed"),
    ]


def test_conversion_before_rejection():
    rule = next(r for r in RULES["convert"] if r["code"] == "4548-4")
    results, logs = evaluate([(rule["code"], rule["from"], 500, "numeric")])
    assert results[0][3] == "IMPLAUSIBLE_VALUE"
    assert logs == [
        (2, "IMPLAUSIBLE_VALUE", "rejected"),
        (2, "UNIT_CONVERTED", "changed"),
    ]
