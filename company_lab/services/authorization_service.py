from company_lab.database import get_connection


def get_effective_permissions(user_id: int) -> list[str]:
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            SELECT DISTINCT p.permission_code
            FROM lab_users u

            JOIN lab_role_permissions rp
                ON u.role_id = rp.role_id

            JOIN lab_permissions p
                ON rp.permission_id = p.permission_id

            WHERE u.user_id = %s
                AND u.is_active = TRUE

            ORDER BY p.permission_code
            """,
            (user_id,)
        )

        return [row[0] for row in cursor.fetchall()]

    finally:
        cursor.close()
        connection.close()


def has_permission(
    user_id: int,
    permission_code: str
) -> bool:
    permissions = get_effective_permissions(user_id)

    return permission_code in permissions