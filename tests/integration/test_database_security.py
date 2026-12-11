import pytest
import mysql.connector

from helpdesk.core.database import get_connection


@pytest.fixture
def cursor():
    connection = get_connection()
    db_cursor = connection.cursor()

    try:
        yield db_cursor
    finally:
        connection.rollback()
        db_cursor.close()
        connection.close()


def assert_access_denied(cursor, query):
    with pytest.raises(mysql.connector.Error) as error:
        cursor.execute(query)

    assert error.value.errno in (1142, 1143)


def test_audit_insert_and_read(cursor):
    cursor.execute(
        """
        INSERT INTO audit_logs (
            actor_type,
            event_type,
            event_source,
            event_description
        )
        VALUES (%s, %s, %s, %s)
        """,
        (
            "SYSTEM",
            "TEST_EVENT",
            "pytest",
            "Testing audit logging"
        )
    )

    audit_id = cursor.lastrowid

    cursor.execute(
        "SELECT event_type FROM audit_logs WHERE audit_id = %s",
        (audit_id,)
    )

    assert cursor.fetchone()[0] == "TEST_EVENT"


@pytest.mark.parametrize(
    "table,column",
    [
        ("audit_logs", "event_description"),
        ("resolution_contracts", "contract_name"),
        ("corrective_actions", "action_description"),
        ("diagnostic_results", "test_name"),
        ("verification_results", "test_name")
    ]
)
def test_append_only_tables(cursor, table, column):
    assert_access_denied(
        cursor,
        f"UPDATE {table} SET {column} = 'modified' WHERE 1 = 0"
    )

    assert_access_denied(
        cursor,
        f"DELETE FROM {table} WHERE 1 = 0"
    )


def test_allowed_verification_update(cursor):
    cursor.execute(
        """
        UPDATE verification_attempts
        SET outcome = 'PASSED'
        WHERE 1 = 0
        """
    )


def test_protected_verification_attempt(cursor):
    assert_access_denied(
        cursor,
        """
        UPDATE verification_attempts
        SET attempt_number = 99
        WHERE 1 = 0
        """
    )

    assert_access_denied(
        cursor,
        "DELETE FROM verification_attempts WHERE 1 = 0"
    )