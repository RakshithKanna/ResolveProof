import pytest
import mysql.connector

from helpdesk.core.database import (
    get_connection as get_helpdesk_connection
)

from company_lab.database import (
    get_connection as get_company_connection
)


def test_helpdesk_connection():
    connection = get_helpdesk_connection()

    try:
        assert connection.is_connected()
        assert connection.database == "resolveproof_db"
    finally:
        connection.close()


def test_company_connection():
    connection = get_company_connection()

    try:
        assert connection.is_connected()
        assert connection.database == "company_lab_db"
    finally:
        connection.close()


def test_helpdesk_cannot_access_company_database():
    connection = get_helpdesk_connection()
    cursor = connection.cursor()

    try:
        with pytest.raises(mysql.connector.Error) as error:
            cursor.execute("USE company_lab_db")

        assert error.value.errno == 1044

    finally:
        cursor.close()
        connection.close()


def test_company_cannot_access_helpdesk_database():
    connection = get_company_connection()
    cursor = connection.cursor()

    try:
        with pytest.raises(mysql.connector.Error) as error:
            cursor.execute("USE resolveproof_db")

        assert error.value.errno == 1044

    finally:
        cursor.close()
        connection.close()