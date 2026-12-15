from helpdesk.core.database import get_connection


EXPECTED_ROLES = {
    "arun": "employee",
    "priya": "employee",
    "meera": "engineer",
    "vikram": "engineer",
    "helpdesk_admin": "admin"
}


def test_seeded_users_and_roles():

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT username, role, is_active
            FROM users
            WHERE username IN (
                'arun',
                'priya',
                'meera',
                'vikram',
                'helpdesk_admin'
            )
            """
        )

        users = cursor.fetchall()

        actual_roles = {
            user["username"]: user["role"]
            for user in users
        }

        assert len(users) == 5
        assert actual_roles == EXPECTED_ROLES

        assert all(
            user["is_active"]
            for user in users
        )

    finally:
        cursor.close()
        connection.close()


def test_seeded_password_hashes():

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            SELECT password_hash
            FROM users
            WHERE username IN (
                'arun',
                'priya',
                'meera',
                'vikram',
                'helpdesk_admin'
            )
            """
        )

        hashes = [
            row[0]
            for row in cursor.fetchall()
        ]

        assert len(hashes) == 5

        assert all(
            value.startswith("$argon2id$")
            for value in hashes
        )

        assert all(
            len(value) <= 255
            for value in hashes
        )

        assert len(set(hashes)) == 5

    finally:
        cursor.close()
        connection.close()