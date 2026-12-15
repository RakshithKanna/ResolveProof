import json

from helpdesk.core.database import get_connection


class ActivityError(ValueError):
    pass


NOTIFICATION_COLUMNS = """
    notification_id,
    recipient_id,
    ticket_id,
    message,
    is_read,
    created_at
"""


def record_event(
    cursor,
    ticket_id,
    actor_id,
    event_type,
    event_source,
    description,
    details=None
):

    actor_type = (
        "SYSTEM" if actor_id is None else "USER"
    )

    cursor.execute(
        """
        INSERT INTO audit_logs (
            ticket_id,
            actor_id,
            actor_type,
            event_type,
            event_source,
            event_description,
            event_details
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (
            ticket_id,
            actor_id,
            actor_type,
            event_type,
            event_source,
            description,
            json.dumps(details or {})
        )
    )


def notify(cursor, recipient_id, ticket_id, message):

    cursor.execute(
        """
        INSERT INTO notifications (
            recipient_id,
            ticket_id,
            message,
            is_read
        )
        VALUES (%s, %s, %s, FALSE)
        """,
        (recipient_id, ticket_id, message)
    )


def notify_reporter(cursor, ticket_id, message):

    cursor.execute(
        """
        INSERT INTO notifications (
            recipient_id,
            ticket_id,
            message,
            is_read
        )
        SELECT reported_by, ticket_id, %s, FALSE
        FROM tickets
        WHERE ticket_id = %s
        """,
        (message, ticket_id)
    )


def list_notifications(
    user_id,
    unread_only=False,
    limit=50,
    offset=0
):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute(
            f"""
            SELECT {NOTIFICATION_COLUMNS}
            FROM notifications
            WHERE recipient_id = %s
                AND (%s = FALSE OR is_read = FALSE)
            ORDER BY notification_id DESC
            LIMIT %s OFFSET %s
            """,
            (user_id, unread_only, limit, offset)
        )

        return cursor.fetchall()

    finally:
        cursor.close()
        connection.close()


def mark_read(notification_id, user_id):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute(
            f"""
            SELECT {NOTIFICATION_COLUMNS}
            FROM notifications
            WHERE notification_id = %s
                AND recipient_id = %s
            FOR UPDATE
            """,
            (notification_id, user_id)
        )

        notification = cursor.fetchone()

        if notification is None:
            raise ActivityError("Notification not found")

        cursor.execute(
            """
            UPDATE notifications
            SET is_read = TRUE
            WHERE notification_id = %s
                AND recipient_id = %s
            """,
            (notification_id, user_id)
        )

        notification["is_read"] = True

        connection.commit()

        return notification

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def list_audit(ticket_id, user, limit=50, offset=0):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute(
            """
            SELECT ticket_id
            FROM tickets
            WHERE ticket_id = %s
                AND (
                    %s = 'admin'
                    OR (
                        %s = 'engineer'
                        AND assigned_engineer_id = %s
                    )
                )
            """,
            (
                ticket_id,
                user["role"],
                user["role"],
                user["user_id"]
            )
        )

        if cursor.fetchone() is None:
            raise ActivityError("Ticket not found")

        cursor.execute(
            """
            SELECT
                audit_id,
                ticket_id,
                actor_id,
                actor_type,
                event_type,
                event_source,
                event_description,
                event_details,
                created_at
            FROM audit_logs
            WHERE ticket_id = %s
            ORDER BY audit_id ASC
            LIMIT %s OFFSET %s
            """,
            (ticket_id, limit, offset)
        )

        rows = cursor.fetchall()

        for row in rows:

            details = row["event_details"]

            if isinstance(
                details,
                (str, bytes, bytearray)
            ):
                row["event_details"] = json.loads(details)

        return rows

    finally:
        cursor.close()
        connection.close()