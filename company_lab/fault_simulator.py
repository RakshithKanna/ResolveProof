import argparse

from company_lab.database import get_connection


ACCESS_SCENARIOS = {
    "missing-access": "Employee",
    "excessive-access": "Admin",
    "restore-access": "HR"
}


def set_user_role(username: str, role_name: str):

    if role_name not in ACCESS_SCENARIOS.values():
        raise ValueError("Unsupported role")

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Retrieve the employee and current role
        cursor.execute(
            """
            SELECT u.user_id, r.role_name
            FROM lab_users u
            JOIN lab_roles r
                ON u.role_id = r.role_id
            WHERE u.username = %s
            """,
            (username,)
        )

        user = cursor.fetchone()

        if user is None:
            raise ValueError("Employee not found")

        # Retrieve the requested role
        cursor.execute(
            """
            SELECT role_id
            FROM lab_roles
            WHERE role_name = %s
            """,
            (role_name,)
        )

        role = cursor.fetchone()

        if role is None:
            raise ValueError("Role not found")

        # Modify the employee's assigned role
        cursor.execute(
            """
            UPDATE lab_users
            SET role_id = %s
            WHERE user_id = %s
            """,
            (
                role["role_id"],
                user["user_id"]
            )
        )

        connection.commit()

        return {
            "username": username,
            "previous_role": user["role_name"],
            "current_role": role_name
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def main():
    parser = argparse.ArgumentParser(
        description="Company Lab fault simulator"
    )

    parser.add_argument(
        "scenario",
        choices=ACCESS_SCENARIOS.keys()
    )

    args = parser.parse_args()

    result = set_user_role(
        "priya",
        ACCESS_SCENARIOS[args.scenario]
    )

    print("Scenario:", args.scenario)
    print("Employee:", result["username"])
    print("Previous role:", result["previous_role"])
    print("Current role:", result["current_role"])
    print("Operation completed successfully.")


if __name__ == "__main__":
    main()