from helpdesk.core.database import get_connection


class AssetUnavailableError(ValueError):
    pass


COLUMNS = """
    ticket_id,
    title,
    description,
    reported_by,
    asset_id,
    assigned_engineer_id,
    suggested_category_id,
    confirmed_category_id,
    provisional_contract_version_id,
    confirmed_contract_version_id,
    status,
    created_at,
    updated_at
"""


def create_ticket(
    title: str,
    description: str,
    asset_id: int,
    reported_by: int
):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Verify that the selected asset exists and is active
        cursor.execute(
            """
            SELECT asset_id
            FROM assets
            WHERE asset_id = %s
                AND is_active = TRUE
            FOR UPDATE
            """,
            (asset_id,)
        )

        if cursor.fetchone() is None:
            raise AssetUnavailableError(
                "Active asset not found"
            )

        # Create the initial incident ticket
        cursor.execute(
            """
            INSERT INTO tickets (
                title,
                description,
                reported_by,
                asset_id,
                status,
                ticket_parameters
            )
            VALUES (%s, %s, %s, %s, 'OPEN', %s)
            """,
            (
                title,
                description,
                reported_by,
                asset_id,
                "{}"
            )
        )

        ticket_id = cursor.lastrowid

        cursor.execute(
            f"""
            SELECT {COLUMNS}
            FROM tickets
            WHERE ticket_id = %s
            """,
            (ticket_id,)
        )

        ticket = cursor.fetchone()

        connection.commit()

        return ticket

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def visibility_condition(user_id: int, role: str):

    if role == "employee":
        return "reported_by = %s", (user_id,)

    if role == "engineer":
        return "assigned_engineer_id = %s", (user_id,)

    if role == "admin":
        return "1 = 1", ()

    raise ValueError("Unsupported user role")


def list_tickets(
    user_id: int,
    role: str,
    limit: int = 50,
    offset: int = 0
):

    condition, parameters = visibility_condition(
        user_id,
        role
    )

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            f"""
            SELECT {COLUMNS}
            FROM tickets
            WHERE {condition}
            ORDER BY ticket_id DESC
            LIMIT %s OFFSET %s
            """,
            (*parameters, limit, offset)
        )

        return cursor.fetchall()

    finally:
        cursor.close()
        connection.close()


def get_ticket(
    ticket_id: int,
    user_id: int,
    role: str
):

    condition, parameters = visibility_condition(
        user_id,
        role
    )

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            f"""
            SELECT {COLUMNS}
            FROM tickets
            WHERE ticket_id = %s
                AND ({condition})
            """,
            (ticket_id, *parameters)
        )

        return cursor.fetchone()

    finally:
        cursor.close()
        connection.close()