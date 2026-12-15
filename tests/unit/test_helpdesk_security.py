import pytest

from helpdesk.core.security import (
    hash_password,
    verify_password
)


def test_correct_password():

    password = "TemporaryTestPassword@123"

    stored_hash = hash_password(password)

    assert verify_password(password, stored_hash)


def test_incorrect_password():

    stored_hash = hash_password(
        "TemporaryTestPassword@123"
    )

    assert not verify_password(
        "WrongPassword",
        stored_hash
    )


def test_unique_password_hashes():

    password = "TemporaryTestPassword@123"

    first_hash = hash_password(password)
    second_hash = hash_password(password)

    assert first_hash != second_hash

    assert verify_password(password, first_hash)
    assert verify_password(password, second_hash)


def test_invalid_hash():

    assert not verify_password(
        "TemporaryTestPassword@123",
        "invalid-hash"
    )


def test_empty_password():

    with pytest.raises(ValueError):
        hash_password("")


def test_password_hash_format():

    stored_hash = hash_password(
        "TemporaryTestPassword@123"
    )

    assert stored_hash.startswith("$argon2id$")
    assert len(stored_hash) <= 255