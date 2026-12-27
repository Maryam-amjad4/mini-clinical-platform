"""Each rule in the research question, tested at its edge."""

import pytest

from clinical.query import RESEARCH_QUESTION, answer, find_group, open_store


def matches(store):
    with open_store(store.out_dir) as db:
        return len(find_group(db, RESEARCH_QUESTION))


def metformin(start="2015-01-10", age=50, name="metformin"):
    return ((name, start, age),)


@pytest.mark.parametrize(
    ("details", "counts"),
    [
        ({}, True),
        ({"diagnosis": "15777000"}, False),  # prediabetes
        ({"diagnosis": None}, False),
        ({"drugs": metformin(age=18)}, True),
        ({"drugs": metformin(age=17)}, False),
        ({"drugs": metformin(name="insulin glargine")}, False),
        ({"drugs": metformin(name="canagliflozin / metformin hydrochloride")}, True),
        ({"labs": [("2015-06-01", 5.7)]}, False),  # must be above, not equal
        ({"labs": [("2015-06-01", 5.71)]}, True),
        ({"labs": [("2015-01-10", 9.0)]}, False),  # same day as the first dose
        ({"labs": [("2015-01-11", 9.0)]}, True),
        ({"labs": [("2014-12-01", 9.0)]}, False),
        ({"labs": [("2014-12-01", 9.0), ("2015-06-01", 5.0)]}, False),
        ({"labs": []}, False),
    ],
)
def test_each_rule(store, details, counts):
    store.add(1, **details)
    assert matches(store) == (1 if counts else 0)


def test_age_and_timing_use_the_earliest_metformin_row(store):
    store.add(
        1, drugs=[("metformin", "2015-01-10", 18), ("metformin", "2014-01-10", 17)]
    )
    assert matches(store) == 0
    store.add(
        1,
        drugs=[("metformin", "2016-01-10", 51), ("metformin", "2015-01-10", 50)],
        labs=[("2015-06-01", 7.0)],
    )
    assert matches(store) == 1


def test_repeated_rows_count_a_patient_once(store):
    store.add(1, labs=[("2015-06-01", 7.0)] * 3, drugs=metformin() * 2)
    assert matches(store) == 1


def test_printed_answer(store):
    store.add(12)
    assert "12 patients" in answer(store.out_dir)


def test_answer_is_given_even_when_nearly_everyone_matches(store):
    store.add(30)
    store.add(3, diagnosis=None)
    assert "30 patients" in answer(store.out_dir)
