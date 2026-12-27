import os
import stat
from concurrent.futures import ThreadPoolExecutor

import pytest

from clinical.guard import Guard
from clinical.query import RESEARCH_QUESTION, Question, count_patients


def people(start, stop):
    return frozenset(f"p{n}" for n in range(start, stop))


@pytest.fixture
def guard(tmp_path):
    return Guard(tmp_path / "private" / "history.sqlite")


@pytest.mark.parametrize(
    ("size", "allowed"), [(0, False), (1, False), (9, False), (10, True)]
)
def test_minimum_group(guard, size, allowed):
    assert guard.allows("q", people(0, size), []) is allowed


@pytest.mark.parametrize(
    ("extra", "allowed"), [(0, True), (1, False), (9, False), (10, True)]
)
def test_gap_between_answers(guard, extra, allowed):
    assert guard.allows("first", people(0, 50), [])
    assert guard.allows("second", people(0, 50 + extra), []) is allowed


def test_same_size_but_different_people_is_still_compared(guard):
    assert guard.allows("first", people(0, 50), [])
    assert not guard.allows("second", people(2, 52), [])


def test_refused_groups_are_not_remembered(guard):
    assert guard.allows("first", people(0, 50), [])
    assert not guard.allows("second", people(0, 55), [])
    assert guard.allows("third", people(0, 60), [])


def test_history_survives_a_restart(guard):
    assert guard.allows("first", people(0, 50), [])
    assert not Guard(guard.history_file).allows("second", people(0, 51), [])


@pytest.mark.skipif(os.name == "nt", reason="Windows has no owner-only mode bits")
def test_history_file_is_private(guard):
    assert stat.S_IMODE(guard.history_file.stat().st_mode) == 0o600


def test_two_close_questions_at_once_cannot_both_pass(guard):
    groups = [people(0, 50 + n) for n in range(8)]
    with ThreadPoolExecutor(8) as pool:
        allowed = list(pool.map(lambda g: guard.allows("q", g, []), groups))
    assert sum(allowed) == 1


def test_exploring_first_cannot_block_the_research_question(store):
    store.add(20)
    store.add(4, labs=[("2015-01-10", 9.0)])
    store.add(30, diagnosis=None, drugs=())
    nearby = Question(**{**vars(RESEARCH_QUESTION), "lab_timing": "same_day_or_later"})
    assert not count_patients(store.out_dir, nearby).answered
    assert count_patients(store.out_dir, RESEARCH_QUESTION).count == 20


def test_leaving_out_a_few_people_from_everyone_is_refused(store):
    store.add(40, gender="F")
    store.add(3, gender="M")
    assert not count_patients(store.out_dir, Question(gender="F")).answered
