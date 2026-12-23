import json

from helpdesk.core.database import get_connection
from helpdesk.repositories import activity_repository
from helpdesk.repositories.identity_repository import current_mapping
from helpdesk.services.identity_service import MappingError


class DiagnosticError(ValueError):

    def __init__(self, message, status_code):

        super().__init__(message)
        self.status_code = status_code


COLUMNS = """
    diagnostic_id,
    ticket_id,
    contract_version_id,
    test_name,
    test_function,
    parameters_snapshot,
    observed_result,
    status,
    error_message,
    collected_at
"""


def deserialize_result(row):

    for field in (
        "parameters_snapshot",
        "observed_result"
    ):

        value = row[field]

        if isinstance(
            value,
            (str, bytes, bytearray)
        ):

            row[field] = json.loads(value)

    return row



def authorized_ticket(
    cursor,
    ticket_id,
    user,
    lock=False
):

    query = """
        SELECT
            ticket_id, reported_by, scope_revision,
            asset_id,
            assigned_engineer_id,
            suggested_category_id,
            confirmed_category_id,
            provisional_contract_version_id,
            confirmed_contract_version_id,
            status
        FROM tickets
        WHERE ticket_id = %s
    """

    if lock:
        query += " FOR UPDATE"

    cursor.execute(
        query,
        (ticket_id,)
    )

    ticket = cursor.fetchone()

    if ticket is None:

        raise DiagnosticError(
            "Ticket not found",
            404
        )

    allowed = (
        user["role"] == "admin"
        or (
            user["role"] == "engineer"
            and ticket["assigned_engineer_id"]
            == user["user_id"]
        )
    )

    if not allowed:

        raise DiagnosticError(
            "Ticket not found",
            404
        )

    return ticket


def load_context(
    cursor,
    ticket_id,
    user,
    lock=False
):

    ticket = authorized_ticket(
        cursor,
        ticket_id,
        user,
        lock
    )

    if ticket["status"] not in (
        "ASSIGNED",
        "INVESTIGATING"
    ):

        raise DiagnosticError(
            "Ticket is not available for diagnostics",
            409
        )

    query = """
        SELECT asset_id, base_url, is_active
        FROM assets
        WHERE asset_id = %s
    """

    if lock:
        query += " FOR UPDATE"

    cursor.execute(
        query,
        (ticket["asset_id"],)
    )

    asset = cursor.fetchone()

    if asset is None or not asset["is_active"]:

        raise DiagnosticError(
            "Active asset not found",
            404
        )

    category_id = (
        ticket["confirmed_category_id"]
        or ticket["suggested_category_id"]
    )

    cursor.execute(
        """
        SELECT category_code
        FROM incident_categories
        WHERE category_id = %s
        """,
        (category_id,)
    )

    category = cursor.fetchone()

    if category is None:

        raise DiagnosticError(
            "Incident category is not available",
            409
        )

    if category["category_code"] == "ACCESS_PERMISSION":
        try:
            mapping = current_mapping(cursor, ticket["reported_by"], ticket["asset_id"], lock)
        except MappingError as error:
            raise DiagnosticError("Administrator must link the reporter to this application", 422) from error
        ticket.update(mapping_id=mapping["mapping_id"], target_user_id=mapping["target_user_id"],
                      target_username=mapping["target_username"])

    return {
        **ticket,
        "base_url": asset["base_url"],
        "category_code": category["category_code"],
        "contract_version_id": (
            ticket["confirmed_contract_version_id"]
            or ticket["provisional_contract_version_id"]
        )
    }


def get_context(ticket_id, user):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        return load_context(
            cursor,
            ticket_id,
            user
        )

    finally:
        cursor.close()
        connection.close()


def save_results(context, user, results):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        # Check that the ticket did not change
        # while the HTTP requests were running
        current = load_context(
            cursor,
            context["ticket_id"],
            user,
            lock=True
        )

        if current != context:

            raise DiagnosticError(
                "Ticket configuration changed during diagnostics",
                409
            )

        saved = []

        for result in results:
            if result["test_function"] == "employee_access_snapshot" and result["status"] == "COLLECTED":
                account = result["observed_result"]["data"]
                if (account["username"] != current.get("target_username")
                        or account["user_id"] != current.get("target_user_id")):
                    raise DiagnosticError("Target identity changed. Ask an administrator to review the mapping", 409)

            parameters = {
                **result["parameters_snapshot"],
                "asset_id": context["asset_id"],
                "scope_revision": context["scope_revision"],
                "mapping_id": context.get("mapping_id"),
                "requested_by": user["user_id"],
                "category_code": context["category_code"],
                "ticket_status": context["status"]
            }

            cursor.execute(
                """
                INSERT INTO diagnostic_results (
                    ticket_id,
                    contract_version_id,
                    test_name,
                    test_function,
                    parameters_snapshot,
                    observed_result,
                    status,
                    error_message
                )
                VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s, %s
                )
                """,
                (
                    context["ticket_id"],
                    context["contract_version_id"],
                    result["test_name"],
                    result["test_function"],
                    json.dumps(parameters),
                    json.dumps(
                        result["observed_result"]
                    ),
                    result["status"],
                    result["error_message"]
                )
            )

            diagnostic_id = cursor.lastrowid

            cursor.execute(
                f"""
                SELECT {COLUMNS}
                FROM diagnostic_results
                WHERE diagnostic_id = %s
                """,
                (diagnostic_id,)
            )

            saved.append(
                deserialize_result(
                    cursor.fetchone()
                )
            )

        activity_repository.record_event(
            cursor,
            context["ticket_id"],
            user["user_id"],
            "DIAGNOSTICS_COLLECTED",
            "diagnostics",
            "Diagnostic evidence recorded",
            {
                "diagnostic_ids": [
                    row["diagnostic_id"] for row in saved
                ],
                "error_count": sum(
                    row["status"] == "ERROR" for row in saved
                )
            }
        )

        connection.commit()

        return saved

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def list_results(
    ticket_id,
    user,
    limit=50,
    offset=0
):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        authorized_ticket(
            cursor,
            ticket_id,
            user
        )

        cursor.execute(
            f"""
            SELECT {COLUMNS}
            FROM diagnostic_results
            WHERE ticket_id = %s
            ORDER BY diagnostic_id DESC
            LIMIT %s OFFSET %s
            """,
            (ticket_id, limit, offset)
        )

        return [
            deserialize_result(row)
            for row in cursor.fetchall()
        ]

    finally:
        cursor.close()
        connection.close()