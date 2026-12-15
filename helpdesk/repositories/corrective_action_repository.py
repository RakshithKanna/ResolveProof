from helpdesk.core.database import get_connection
from helpdesk.repositories import activity_repository

from helpdesk.repositories.investigation_repository import (
    load_ticket,
    InvestigationError
)


COLUMNS = """
    action_id,
    ticket_id,
    engineer_id,
    action_description,
    created_at
"""


ALLOWED_STATES = {
    "INVESTIGATING",
    "VERIFICATION_FAILED",
    "EVIDENCE_REQUIRED"
}


def record_action(
    ticket_id,
    user,
    action_description
):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        ticket = load_ticket(
            cursor,
            ticket_id,
            user,
            lock=True,
            write=True
        )

        if ticket["status"] not in ALLOWED_STATES:

            raise InvestigationError(
                "Ticket is not ready for a corrective action",
                409
            )

        if (
            ticket["confirmed_category_id"] is None
            or ticket["confirmed_contract_version_id"] is None
            or not ticket["root_cause"]
            or not ticket["ticket_parameters"]
        ):

            raise InvestigationError(
                "Investigation must be confirmed first",
                409
            )

        # Record the corrective action permanently
        cursor.execute(
            """
            INSERT INTO corrective_actions (
                ticket_id,
                engineer_id,
                action_description
            )
            VALUES (%s, %s, %s)
            """,
            (
                ticket_id,
                user["user_id"],
                action_description
            )
        )

        action_id = cursor.lastrowid

        # Submit the ticket for verification
        cursor.execute(
            """
            UPDATE tickets
            SET status = 'PENDING_VERIFICATION'
            WHERE ticket_id = %s
            """,
            (ticket_id,)
        )

        cursor.execute(
            f"""
            SELECT {COLUMNS}
            FROM corrective_actions
            WHERE action_id = %s
            """,
            (action_id,)
        )

        action = cursor.fetchone()

        activity_repository.record_event(
            cursor,
            ticket_id,
            user["user_id"],
            "CORRECTIVE_ACTION_RECORDED",
            "corrective_actions",
            "Corrective action recorded and submitted for verification",
            {
                "action_id": action_id,
                "status": "PENDING_VERIFICATION"
            }
        )

        activity_repository.notify_reporter(
            cursor,
            ticket_id,
            f"Ticket #{ticket_id} has been submitted for verification."
        )

        connection.commit()

        return {
            "action": action,
            "ticket_status": "PENDING_VERIFICATION"
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def list_actions(
    ticket_id,
    user,
    limit=50,
    offset=0
):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        # Verify ticket-level authorization
        load_ticket(
            cursor,
            ticket_id,
            user
        )

        cursor.execute(
            f"""
            SELECT {COLUMNS}
            FROM corrective_actions
            WHERE ticket_id = %s
            ORDER BY action_id DESC
            LIMIT %s OFFSET %s
            """,
            (ticket_id, limit, offset)
        )

        return cursor.fetchall()

    finally:
        cursor.close()
        connection.close()