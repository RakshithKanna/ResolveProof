from helpdesk.core.database import get_connection


def find_login_user(username: str):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                user_id,
                username,
                password_hash,
                is_active
            FROM users
            WHERE username = %s
            """,
            (username,)
        )

        return cursor.fetchone()

    finally:
        cursor.close()
        connection.close()


def get_active_user(user_id: int):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                user_id,
                full_name,
                username,
                role
            FROM users
            WHERE user_id = %s
                AND is_active = TRUE
            """,
            (user_id,)
        )

        return cursor.fetchone()

    finally:
        cursor.close()
        connection.close()