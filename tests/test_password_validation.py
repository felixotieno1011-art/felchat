import pytest
from pydantic import ValidationError

from app.auth.schemas import RegisterIn, LoginIn


@pytest.mark.parametrize("schema", [RegisterIn, LoginIn])
def test_rejects_password_shorter_than_8_characters(schema):
    with pytest.raises(ValidationError):
        schema(email="test@example.com", password="short7")


@pytest.mark.parametrize("schema", [RegisterIn, LoginIn])
def test_accepts_password_with_8_characters(schema):
    result = schema(email="test@example.com", password="password8")
    assert result.password == "password8"


@pytest.mark.parametrize("schema", [RegisterIn, LoginIn])
def test_accepts_password_of_exactly_72_bytes(schema):
    password = "a" * 72
    result = schema(email="test@example.com", password=password)
    assert result.password == password


@pytest.mark.parametrize("schema", [RegisterIn, LoginIn])
def test_rejects_password_over_72_bytes(schema):
    password = "a" * 73

    with pytest.raises(ValidationError):
        schema(email="test@example.com", password=password)


@pytest.mark.parametrize("schema", [RegisterIn, LoginIn])
def test_checks_utf8_bytes_not_only_character_count(schema):
    password = "é" * 37

    assert len(password) == 37
    assert len(password.encode("utf-8")) == 74

    with pytest.raises(ValidationError):
        schema(email="test@example.com", password=password)
