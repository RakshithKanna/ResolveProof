import argparse

from company_lab.database import get_connection


SCENARIOS = {
    "break-function": "",
    "incomplete-repair": "   ",
    "restore-function": "Sample employee records."
}


def set_resource_content(
    resource_key: str,
    content: str
):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            SELECT resource_id
            FROM lab_resources
            WHERE resource_key = %s
            FOR UPDATE
            """,
            (resource_key,)
        )

        resource = cursor.fetchone()

        if resource is None:
            raise ValueError("Resource not found")

        cursor.execute(
            """
            UPDATE lab_resources
            SET resource_content = %s
            WHERE resource_id = %s
            """,
            (content, resource[0])
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def main():
    parser = argparse.ArgumentParser(
        description="Company Lab application fault simulator"
    )

    parser.add_argument(
        "scenario",
        choices=SCENARIOS.keys()
    )

    args = parser.parse_args()

    set_resource_content(
        "employee_records",
        SCENARIOS[args.scenario]
    )

    print("Scenario:", args.scenario)
    print("Resource: employee_records")
    print("Operation completed successfully.")


if __name__ == "__main__":
    main()