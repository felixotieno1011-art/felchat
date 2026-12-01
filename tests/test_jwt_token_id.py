from app.core.security import create_access_token, decode_access_token


def test_access_token_contains_jti():
    token = create_access_token(subject="user-123")
    payload = decode_access_token(token)

    assert "jti" in payload
    assert isinstance(payload["jti"], str)
    assert len(payload["jti"]) > 0


def test_each_access_token_has_unique_jti():
    token_one = create_access_token(subject="user-123")
    token_two = create_access_token(subject="user-123")

    payload_one = decode_access_token(token_one)
    payload_two = decode_access_token(token_two)

    assert payload_one["jti"] != payload_two["jti"]


def test_access_token_keeps_user_subject():
    token = create_access_token(subject="user-123")
    payload = decode_access_token(token)

    assert payload["sub"] == "user-123"
