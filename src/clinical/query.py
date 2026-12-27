"""Count questions over the private store. Returns totals, never patients."""

import math
from dataclasses import asdict, dataclass
from pathlib import Path

import duckdb

from clinical.guard import MIN_GROUP, Guard
from clinical.ingest import InputError

# One message for every refusal, so the wording never hints at the real number.
REFUSAL = (
    f"Not answered. This count could expose a small group: it covers fewer than {MIN_GROUP} "
    f"patients, or differs from an earlier answer by fewer than {MIN_GROUP}."
)

COMPARISONS = (">", ">=", "<", "<=")
TIMINGS = {
    "any": "TRUE",
    "later_day": "o.obs_date > f.start_date",
    "same_day_or_later": "o.obs_date >= f.start_date",
}


class QueryError(InputError):
    """The question is incomplete or not allowed. Safe to show."""


@dataclass(frozen=True)
class Question:
    diagnosis: str | None = None
    drug: str | None = None
    min_age_at_first_drug: int | None = None
    lab_code: str | None = None
    lab_comparison: str | None = None
    lab_value: float | None = None
    lab_timing: str = "any"
    gender: str | None = None

    def __post_init__(self):
        lab_parts = (self.lab_code, self.lab_comparison, self.lab_value)
        if any(p is not None for p in lab_parts) and None in lab_parts:
            raise QueryError("A lab filter needs a test, a comparison and a value.")
        if self.lab_comparison is not None and self.lab_comparison not in COMPARISONS:
            raise QueryError("Unknown lab comparison.")
        if self.lab_value is not None and not math.isfinite(self.lab_value):
            raise QueryError("The lab value must be a normal number.")
        if self.lab_timing not in TIMINGS:
            raise QueryError("Unknown lab timing.")
        if self.lab_timing != "any" and (self.drug is None or self.lab_code is None):
            raise QueryError("Lab timing needs both a drug and a lab test.")
        if self.min_age_at_first_drug is not None and self.drug is None:
            raise QueryError("Age at first drug needs a drug.")
        if self.drug is not None and len(self.drug.strip()) < 3:
            raise QueryError("A drug name needs at least 3 letters.")


@dataclass(frozen=True)
class Result:
    answered: bool
    count: int | None
    message: str


RESEARCH_QUESTION = Question(
    diagnosis="44054006",
    drug="metformin",
    min_age_at_first_drug=18,
    lab_code="4548-4",
    lab_comparison=">",
    lab_value=5.7,
    lab_timing="later_day",
)


def open_store(out_dir: Path) -> duckdb.DuckDBPyConnection:
    store = out_dir / "clinical.duckdb"
    if not store.is_file():
        raise QueryError("No clean store found. Run the pipeline first.")
    return duckdb.connect(str(store), read_only=True)


def find_group(db: duckdb.DuckDBPyConnection, question: Question) -> frozenset[str]:
    """Patients who match every filter. Internal use only: callers must release a count."""
    joins, where, join_values, where_values = [], [], [], []

    if question.drug is not None:
        # The first start date is found before any other filter can remove rows.
        joins.append("""JOIN (
            SELECT patient_id, min(start_date) AS start_date,
                   arg_min(age_at_event, start_date) AS age
            FROM medications WHERE contains(lower(generic_name), lower(?))
            GROUP BY patient_id) f ON f.patient_id = p.patient_id""")
        join_values.append(question.drug.strip())
    if question.min_age_at_first_drug is not None:
        where.append("f.age >= ?")
        where_values.append(question.min_age_at_first_drug)
    if question.diagnosis is not None:
        where.append(
            "EXISTS (SELECT 1 FROM conditions c WHERE c.patient_id = p.patient_id AND c.code = ?)"
        )
        where_values.append(question.diagnosis)
    if question.lab_code is not None:
        # The comparison and timing come from fixed lists above, never from user text.
        where.append(f"""EXISTS (SELECT 1 FROM observations o
            WHERE o.patient_id = p.patient_id AND o.code = ?
              AND o.value_num {question.lab_comparison} ? AND {TIMINGS[question.lab_timing]})""")
        where_values += [question.lab_code, question.lab_value]
    if question.gender is not None:
        where.append("p.gender = ?")
        where_values.append(question.gender)

    sql = f"SELECT p.patient_id FROM patients p {' '.join(joins)}"
    if where:
        sql += " WHERE " + " AND ".join(where)
    return frozenset(
        row[0] for row in db.execute(sql, join_values + where_values).fetchall()
    )


def reserved_groups(db: duckdb.DuckDBPyConnection) -> list[frozenset[str]]:
    """Totals that are public from the start: everyone, and the research question.

    Reserving them means an exploratory query can never block the main answer.
    """
    groups = [find_group(db, Question()), find_group(db, RESEARCH_QUESTION)]
    return [g for g in groups if len(g) >= MIN_GROUP]


def describe(question: Question) -> str:
    used = {k: v for k, v in asdict(question).items() if v is not None and v != "any"}
    return ", ".join(f"{k}={v}" for k, v in used.items()) or "all patients"


def count_patients(out_dir: Path, question: Question) -> Result:
    with open_store(out_dir) as db:
        group = find_group(db, question)
        reserved = reserved_groups(db)
    guard = Guard(out_dir / "private" / "query_history.sqlite")
    if not guard.allows(describe(question), group, reserved):
        return Result(False, None, REFUSAL)
    return Result(True, len(group), f"{len(group):,} patients")


def list_options(out_dir: Path) -> dict[str, list[dict]]:
    """Choices for the query screen. Anything held by fewer than 10 patients is left out."""
    with open_store(out_dir) as db:

        def rows(sql: str) -> list[dict]:
            cursor = db.execute(sql, [MIN_GROUP])
            # The store may spell a column as CODE. The screen needs one spelling.
            names = [column[0].lower() for column in cursor.description]
            return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

        return {
            "diagnoses": rows("""SELECT code, min(description) AS label FROM conditions
                GROUP BY code HAVING count(DISTINCT patient_id) >= ? ORDER BY label"""),
            "drugs": rows("""SELECT generic_name AS code, generic_name AS label FROM medications
                GROUP BY generic_name HAVING count(DISTINCT patient_id) >= ? ORDER BY label"""),
            "labs": rows("""SELECT code, max(description) AS label, min(unit) AS unit
                FROM observations WHERE value_num IS NOT NULL
                GROUP BY code HAVING count(DISTINCT patient_id) >= ? ORDER BY label"""),
        }


def answer(out_dir: Path) -> str:
    result = count_patients(Path(out_dir), RESEARCH_QUESTION)
    return (
        "Patients aged 18 or over at their first metformin date, with type 2 diabetes,\n"
        "and at least one HbA1c above 5.7% on a later day:\n\n"
        f"  {result.message}"
    )
