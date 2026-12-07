import pytest
from validator import validate_signup


def test_normalizes_email_and_accepts_valid_age():
    res = validate_signup({"email": "  Alice@Example.COM ", "age": 29})
    assert res == {"email": "alice@example.com", "age": 29, "ok": True}


def test_rejects_underage_or_negative_age():
    with pytest.raises(ValueError, match="age"):
        validate_signup({"email": "bob@example.com", "age": -5})
    with pytest.raises(ValueError, match="age"):
        validate_signup({"email": "bob@example.com", "age": 12})


def test_rejects_non_int_age():
    with pytest.raises(ValueError, match="age"):
        validate_signup({"email": "bob@example.com", "age": "25"})
