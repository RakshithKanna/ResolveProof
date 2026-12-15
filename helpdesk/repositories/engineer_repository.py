from helpdesk.core.database import get_connection


class UnknownCategoryError(ValueError):
    pass


def list_categories():

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                category_id,
                category_code,
                category_name
            FROM incident_categories
            ORDER BY category_id
            """
        )

        return cursor.fetchall()

    finally:
        cursor.close()
        connection.close()


def list_engineers(category_id=None):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                u.user_id,
                u.full_name,
                u.username,
                c.category_id,
                c.category_code,
                c.category_name

            FROM users u

            LEFT JOIN engineer_specializations es
                ON u.user_id = es.engineer_id

            LEFT JOIN incident_categories c
                ON es.category_id = c.category_id

            WHERE u.role = 'engineer'
                AND u.is_active = TRUE

                AND (
                    %s IS NULL

                    OR EXISTS (
                        SELECT 1
                        FROM engineer_specializations e
                        WHERE e.engineer_id = u.user_id
                            AND e.category_id = %s
                    )
                )

            ORDER BY u.user_id, c.category_id
            """,
            (category_id, category_id)
        )

        rows = cursor.fetchall()

        engineers = {}

        for row in rows:

            user_id = row["user_id"]

            if user_id not in engineers:

                engineers[user_id] = {
                    "user_id": user_id,
                    "full_name": row["full_name"],
                    "username": row["username"],
                    "specializations": []
                }

            if row["category_id"] is not None:

                engineers[user_id]["specializations"].append({
                    "category_id": row["category_id"],
                    "category_code": row["category_code"],
                    "category_name": row["category_name"]
                })

        return list(engineers.values())

    finally:
        cursor.close()
        connection.close()


def find_eligible_engineers(category_id: int):

    return list_engineers(category_id)


def replace_specializations(
    engineer_id: int,
    category_ids: list[int]
):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Verify that the user is an active engineer
        cursor.execute(
            """
            SELECT user_id, full_name, username
            FROM users
            WHERE user_id = %s
                AND role = 'engineer'
                AND is_active = TRUE
            FOR UPDATE
            """,
            (engineer_id,)
        )

        engineer = cursor.fetchone()

        if engineer is None:
            connection.rollback()
            return None

        # Retrieve valid incident categories
        cursor.execute(
            """
            SELECT
                category_id,
                category_code,
                category_name
            FROM incident_categories
            ORDER BY category_id
            """
        )

        categories = cursor.fetchall()

        valid_ids = {
            category["category_id"]
            for category in categories
        }

        if not set(category_ids).issubset(valid_ids):
            raise UnknownCategoryError(
                "One or more categories do not exist"
            )

        # Remove previous specialization mappings
        cursor.execute(
            """
            DELETE FROM engineer_specializations
            WHERE engineer_id = %s
            """,
            (engineer_id,)
        )

        # Insert the new specialization mappings
        if category_ids:

            cursor.executemany(
                """
                INSERT INTO engineer_specializations (
                    engineer_id,
                    category_id
                )
                VALUES (%s, %s)
                """,
                [
                    (engineer_id, category_id)
                    for category_id in category_ids
                ]
            )

        engineer["specializations"] = [
            category
            for category in categories
            if category["category_id"] in category_ids
        ]

        connection.commit()

        return engineer

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()