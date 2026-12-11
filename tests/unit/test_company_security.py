import pytest

from company_lab.security import (
    hash_password,
    verify_password
)


TEST_PASSWORD = "DemoPassword@123"


def test_password_hashing():
    hashed = hash_password(TEST_PASSWORD)

    assert hashed != TEST_PASSWORD
    assert hashed.startswith("$argon2id$")
    assert len(hashed) <= 255


def test_correct_password():
    hashed = hash_password(TEST_PASSWORD)

    assert verify_password(TEST_PASSWORD, hashed) is True


def test_incorrect_password():
    hashed = hash_password(TEST_PASSWORD)

    assert verify_password("WrongPassword", hashed) is False


def test_random_salt():
    first_hash = hash_password(TEST_PASSWORD)
    second_hash = hash_password(TEST_PASSWORD)

    assert first_hash != second_hash

    assert verify_password(TEST_PASSWORD, first_hash)
    assert verify_password(TEST_PASSWORD, second_hash)


def test_invalid_hash():
    assert verify_password(
        TEST_PASSWORD,
        "invalid_hash"
    ) is False


def test_empty_password():
    with pytest.raises(ValueError):
        hash_password("")