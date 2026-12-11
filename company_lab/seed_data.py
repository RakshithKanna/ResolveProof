from getpass import getpass

from company_lab.database import get_connection
from company_lab.security import hash_password


ROLES = {
    "Employee": "Standard employee",
    "HR": "Human resources employee",
    "Admin": "Company administrator"
}

PERMISSIONS = {
    "notices.read": "Read company notices",
    "employees.read": "Read employee records",
    "salary.read": "Read salary records",
    "settings.read": "Read system settings"
}

ROLE_PERMISSIONS = {
    "Employee": [
        "notices.read"
    ],
    "HR": [
        "notices.read",
        "employees.read",
        "salary.read"
    ],
    "Admin": [
        "notices.read",
        "employees.read",
        "salary.read",
        "settings.read"
    ]
}

USERS = [
    ("Arun", "arun", "Employee"),
    ("Priya", "priya", "HR"),
    ("Karthik", "karthik", "Admin")
]

RESOURCES = [
    (
        "company_notices",
        "Company Notices",
        "Welcome to the company portal.",
        "notices.read"
    ),
    (
        "employee_records",
        "Employee Records",
        "Sample employee records.",
        "employees.read"
    ),
    (
        "salary_records",
        "Salary Records",
        "Sample salary information.",
        "salary.read"
    ),
    (
        "system_settings",
        "System Settings",
        "Sample internal system configuration.",
        "settings.read"
    )
]


def seed_database():
    connection = get_connection()
    cursor = connection.cursor()

    try:
        tables = [
            "lab_roles",
            "lab_permissions",
            "lab_users",
            "lab_role_permissions",
            "lab_resources"
        ]

        # Prevent accidental duplicate initialization
        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")

            if cursor.fetchone()[0] > 0:
                print("Company Lab is not empty. Seeding cancelled.")
                return

        role_ids = {}
        permission_ids = {}

        # 1. Insert roles
        for name, description in ROLES.items():
            cursor.execute(
                """
                INSERT INTO lab_roles
                    (role_name, description)
                VALUES (%s, %s)
                """,
                (name, description)
            )

            role_ids[name] = cursor.lastrowid

        # 2. Insert permissions
        for code, description in PERMISSIONS.items():
            cursor.execute(
                """
                INSERT INTO lab_permissions
                    (permission_code, description)
                VALUES (%s, %s)
                """,
                (code, description)
            )

            permission_ids[code] = cursor.lastrowid

        # 3. Assign permissions to roles
        for role, permissions in ROLE_PERMISSIONS.items():
            for permission in permissions:
                cursor.execute(
                    """
                    INSERT INTO lab_role_permissions
                        (role_id, permission_id)
                    VALUES (%s, %s)
                    """,
                    (
                        role_ids[role],
                        permission_ids[permission]
                    )
                )

        # 4. Create employee accounts
        for full_name, username, role in USERS:
            password = getpass(
                f"Create a demo password for {username}: "
            )

            if len(password) < 12:
                raise ValueError(
                    "Password must contain at least 12 characters"
                )

            cursor.execute(
                """
                INSERT INTO lab_users
                    (full_name, username, password_hash, role_id)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    full_name,
                    username,
                    hash_password(password),
                    role_ids[role]
                )
            )

        # 5. Insert protected resources
        for key, name, content, permission in RESOURCES:
            cursor.execute(
                """
                INSERT INTO lab_resources (
                    resource_key,
                    resource_name,
                    resource_content,
                    required_permission_id
                )
                VALUES (%s, %s, %s, %s)
                """,
                (
                    key,
                    name,
                    content,
                    permission_ids[permission]
                )
            )

        connection.commit()

        print("Company Lab seeded successfully.")
        print("Roles created: 3")
        print("Permissions created: 4")
        print("Role-permission mappings created: 8")
        print("Employee accounts created: 3")
        print("Protected resources created: 4")

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    seed_database()