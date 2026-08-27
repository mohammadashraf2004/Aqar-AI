import jwt
import pytest

from core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)

pytestmark = pytest.mark.unit


def test_password_hash_roundtrip():
    h = hash_password("s3cret-pw")
    assert h != "s3cret-pw"
    assert verify_password("s3cret-pw", h)
    assert not verify_password("wrong", h)


def test_access_token_carries_claims_and_type():
    tok = create_access_token("7", role="developer_admin", developer_id=3)
    payload = decode_token(tok, expected_type="access")
    assert payload["sub"] == "7"
    assert payload["type"] == "access"
    assert payload["role"] == "developer_admin"
    assert payload["developer_id"] == 3
    assert "jti" in payload


def test_wrong_token_type_rejected():
    refresh = create_refresh_token("7")
    with pytest.raises(jwt.PyJWTError):
        decode_token(refresh, expected_type="access")


def test_tampered_token_rejected():
    tok = create_access_token("7")
    with pytest.raises(jwt.PyJWTError):
        decode_token(tok + "x")
