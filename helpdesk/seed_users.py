from getpass import getpass

from helpdesk.core.database import get_connection
from helpdesk.core.security import hash_password


DEMO_USERS = [
    ("Arun", "arun", "employee"),
    ("Priya", "priya", "employee"),
    ("Meera", "meera", "engineer"),
    ("Vikram", "vikram", "engineer"),
    ("Helpdesk Admin", "helpdesk_admin", "admin")
]


def collect_passwords():

    passwords = {}

    for full_name, username, role in DEMO_USERS:

        print(f"\nUser: {full_name}")
        print(f"Username: {username}")
        print(f"Role: {role}")

        password = getpass("Create password: ")
        confirmation = getpass("Confirm password: ")

        if not 12 <= len(password) <= 256:
            raise ValueError(
                "Password must contain 12 to 256 characters"
            )

        if password != confirmation:
            raise ValueError("Passwords do not match")

        passwords[username] = password

    return passwords


def seed_users(passwords):

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "SELECT COUNT(*) FROM users"
        )

        count = cursor.fetchone()[0]

        if count != 0:
            raise RuntimeError(
                "Users table is not empty. "
                "Seeding cancelled to protect existing accounts."
            )

        for full_name, username, role in DEMO_USERS:

            cursor.execute(
                """
                INSERT INTO users (
                    full_name,
                    username,
                    password_hash,
                    role,
                    is_active
                )
                VALUES (%s, %s, %s, %s, TRUE)
                """,
                (
                    full_name,
                    username,
                    hash_password(passwords[username]),
                    role
                )
            )

        connection.commit()

        print("\nResolveProof users created successfully.")
        print("Employees: 2")
        print("Engineers: 2")
        print("Administrators: 1")
        print("Total users: 5")

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def main():

    print("ResolveProof initial user setup")
    print("Use unique passwords for each account.")

    passwords = collect_passwords()

    seed_users(passwords)


if __name__ == "__main__":
    main()