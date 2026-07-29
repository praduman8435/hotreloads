import pytest
from pydantic import ValidationError

from schemas import JobCreateRequest


def test_valid_input_is_accepted():
    req = JobCreateRequest(input="hello platform")
    assert req.input == "hello platform"


def test_empty_input_is_rejected():
    with pytest.raises(ValidationError):
        JobCreateRequest(input="")


def test_too_long_input_is_rejected():
    with pytest.raises(ValidationError):
        JobCreateRequest(input="x" * 5001)
