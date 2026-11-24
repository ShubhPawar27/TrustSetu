"""Unit test suite for core security primitives."""

import pytest
from trustsetu.core.security import (
    create_csrf_token,
    create_session_token,
    decode_session_token,
    generate_secure_token,
    hash_password,
    verify_csrf_token,
    verify_password,
)


def test_password_hashing():
    plaintext = "SecurePassword123!"
    hashed = hash_password(plaintext)
    assert hashed != plaintext
    assert verify_password(plaintext, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_session_token_roundtrip():
    user_id = "123e4567-e89b-12d3-a456-426614174000"
    token = create_session_token(user_id)
    assert isinstance(token, str)
    decoded_uid = decode_session_token(token)
    assert decoded_uid == user_id


def test_session_token_tampered():
    user_id = "123e4567-e89b-12d3-a456-426614174000"
    token = create_session_token(user_id)
    tampered = token + "xyz"
    assert decode_session_token(tampered) is None


def test_csrf_token_verification():
    user_id = "123e4567-e89b-12d3-a456-426614174000"
    session_token = create_session_token(user_id)
    csrf_token = create_csrf_token(session_token)

    assert verify_csrf_token(csrf_token, session_token) is True

    # Another session token shouldn't match
    other_session_token = create_session_token("223e4567-e89b-12d3-a456-426614174000")
    assert verify_csrf_token(csrf_token, other_session_token) is False


def test_generate_secure_token():
    t1 = generate_secure_token(32)
    t2 = generate_secure_token(32)
    assert t1 != t2
    assert len(t1) > 20
