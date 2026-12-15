from pathlib import Path
from string import hexdigits

from dotenv import dotenv_values

from company_lab.database import get_connection


ENV_PATH = Path(__file__).resolve().parents[2] / ".env"

APPROVED_DB_ACCOUNT = "company_lab_app"

APPROVED_PRIVILEGES = {
    "SELECT",
    "INSERT",
    "UPDATE",
    "DELETE"
}


def get_diagnostic_key():
    key = dotenv_values(ENV_PATH).get(
        "COMPANY_DIAGNOSTIC_API_KEY"
    )

    if (
        not key
        or len(key) != 64
        or any(char not in hexdigits for char in key)
    ):
        raise RuntimeError(
            "Invalid diagnostic API key configuration"
        )

    return key


def get_user_access_snapshot(user_id: int):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                u.user_id,
                u.username,
                u.is_active,
                r.role_name AS role,
                p.permission_code
            FROM lab_users u

            JOIN lab_roles r
                ON u.role_id = r.role_id

            LEFT JOIN lab_role_permissions rp
                ON u.role_id = rp.role_id
                AND u.is_active = TRUE

            LEFT JOIN lab_permissions p
                ON rp.permission_id = p.permission_id

            WHERE u.user_id = %s
            ORDER BY p.permission_code
            """,
            (user_id,)
        )

        rows = cursor.fetchall()

        if not rows:
            return None

        user = rows[0]

        permissions = [
            row["permission_code"]
            for row in rows
            if row["permission_code"] is not None
        ]

        cursor.execute(
            """
            SELECT
                r.resource_key,
                p.permission_code
            FROM lab_resources r

            JOIN lab_permissions p
                ON r.required_permission_id = p.permission_id

            ORDER BY r.resource_key
            """
        )

        resources = cursor.fetchall()

        access_policy = []

        for resource in resources:
            access_policy.append({
                "resource_key": resource["resource_key"],
                "required_permission":
                    resource["permission_code"],
                "access_allowed": (
                    bool(user["is_active"])
                    and resource["permission_code"] in permissions
                )
            })

        return {
            "user_id": user["user_id"],
            "username": user["username"],
            "role": user["role"],
            "is_active": bool(user["is_active"]),
            "effective_permissions": permissions,
            "resource_access": access_policy
        }

    finally:
        cursor.close()
        connection.close()


def check_database():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                CURRENT_USER() AS database_account,
                DATABASE() AS database_name
            """
        )

        database_info = cursor.fetchone()

        cursor.execute(
            """
            SELECT COUNT(*) AS employee_count
            FROM lab_users
            """
        )

        result = cursor.fetchone()

        account = database_info["database_account"]

        username, host = account.rsplit("@", 1)

        grantee = f"'{username}'@'{host}'"

        # Inspect actual directly granted schema privileges
        cursor.execute(
            """
            SELECT DISTINCT PRIVILEGE_TYPE
            FROM INFORMATION_SCHEMA.SCHEMA_PRIVILEGES
            WHERE GRANTEE = %s
            ORDER BY PRIVILEGE_TYPE
            """,
            (grantee,)
        )

        privileges = {
            row["PRIVILEGE_TYPE"]
            for row in cursor.fetchall()
        }

        unexpected_privileges = (
            privileges - APPROVED_PRIVILEGES
        )

        return {
            "connected": True,
            "query_successful": True,
            "database_account": account,
            "database_name": database_info["database_name"],
            "employee_count": result["employee_count"],

            "approved_account": (
                username == APPROVED_DB_ACCOUNT
            ),

            "schema_privileges": sorted(privileges),

            "unexpected_schema_privileges": sorted(
                unexpected_privileges
            )
        }

    finally:
        cursor.close()
        connection.close()