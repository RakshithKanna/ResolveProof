from company_lab.database import get_connection


def get_resource_for_user(
    user_id: int,
    resource_key: str
):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                r.resource_key,
                r.resource_name,

                rp.permission_id IS NOT NULL
                    AS access_allowed,

                CASE
                    WHEN rp.permission_id IS NOT NULL
                    THEN r.resource_content
                    ELSE NULL
                END AS resource_content

            FROM lab_resources r

            LEFT JOIN lab_users u
                ON u.user_id = %s
                AND u.is_active = TRUE

            LEFT JOIN lab_role_permissions rp
                ON rp.role_id = u.role_id
                AND rp.permission_id = r.required_permission_id

            WHERE r.resource_key = %s
            """,
            (user_id, resource_key)
        )

        return cursor.fetchone()

    finally:
        cursor.close()
        connection.close()