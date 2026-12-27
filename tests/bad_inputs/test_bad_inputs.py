import pytest

from clinical.bad_inputs import all_checks


@pytest.mark.parametrize("name", list(all_checks()))
def test_bad_input_is_handled(name, tmp_path):
    result = all_checks()[name](tmp_path / name)
    assert result.passed, result.response
