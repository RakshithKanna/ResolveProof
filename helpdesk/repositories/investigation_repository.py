import json

from helpdesk.core.database import get_connection
from helpdesk.engines.coverage import incident_checks
from helpdesk.core.resource_catalog import APPROVED_BASE_URL
from helpdesk.repositories import activity_repository
from helpdesk.repositories.identity_repository import current_mapping

from helpdesk.core.recovery_profiles import (
    binding,
    get_profile,
    bind_parameters
)


class InvestigationError(ValueError):

    def __init__(self, message, status_code):

        super().__init__(message)
        self.status_code = status_code


def decode_json(value):

    if isinstance(value, (str, bytes, bytearray)):
        return json.loads(value)

    return value


def load_ticket(
    cursor,
    ticket_id,
    user,
    lock=False,
    write=False
):

    query = """
        SELECT
            ticket_id, reported_by, incident_scope, scope_revision,
            affected_resource_key, affected_operation,
            asset_id,
            assigned_engineer_id,
            suggested_category_id,
            confirmed_category_id,
            provisional_contract_version_id,
            confirmed_contract_version_id,
            root_cause,
            ticket_parameters,
            status
        FROM tickets
        WHERE ticket_id = %s
    """

    if lock:
        query += " FOR UPDATE"

    cursor.execute(query, (ticket_id,))

    ticket = cursor.fetchone()

    if ticket is None:
        raise InvestigationError(
            "Ticket not found",
            404
        )

    assigned = (
        user["role"] == "engineer"
        and ticket["assigned_engineer_id"]
        == user["user_id"]
    )

    if write:
        allowed = assigned
    else:
        allowed = assigned or user["role"] == "admin"

    if not allowed:
        raise InvestigationError(
            "Ticket not found",
            404
        )

    ticket["incident_scope"] = decode_json(ticket["incident_scope"])
    ticket["ticket_parameters"] = (
        decode_json(ticket["ticket_parameters"])
        or {}
    )

    return ticket


def start_investigation(ticket_id, user):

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

        if ticket["status"] != "ASSIGNED":

            raise InvestigationError(
                "Only assigned tickets can begin investigation",
                409
            )

        cursor.execute(
            """
            UPDATE tickets
            SET status = 'INVESTIGATING'
            WHERE ticket_id = %s
            """,
            (ticket_id,)
        )

        result = load_ticket(
            cursor,
            ticket_id,
            user
        )

        activity_repository.record_event(
            cursor,
            ticket_id,
            user["user_id"],
            "INVESTIGATION_STARTED",
            "investigation",
            "Engineer started investigation"
        )

        activity_repository.notify_reporter(
            cursor,
            ticket_id,
            f"Investigation has started for ticket #{ticket_id}."
        )

        connection.commit()

        return result

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def confirm_investigation(ticket_id, user, data):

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

        if ticket["status"] != "INVESTIGATING":

            raise InvestigationError(
                "Ticket must be under investigation",
                409
            )

        if (
            ticket["confirmed_contract_version_id"] is not None
            or ticket["confirmed_category_id"] is not None
        ):

            raise InvestigationError(
                "Investigation is already confirmed",
                409
            )

        profile = get_profile(data.profile_key)

        # Validate the active application asset
        cursor.execute(
            """
            SELECT asset_id
            FROM assets
            WHERE asset_id = %s
                AND is_active = TRUE
                AND base_url = %s
            FOR UPDATE
            """,
            (
                ticket["asset_id"],
                APPROVED_BASE_URL
            )
        )

        if cursor.fetchone() is None:

            raise InvestigationError(
                "Approved active asset not found",
                404
            )

        # Validate the selected contract
        cursor.execute(
            """
            SELECT
                rc.contract_version_id,
                rc.contract_code,
                rc.version_number,
                rc.category_id,
                rc.asset_id,
                rc.contract_definition,
                c.category_code

            FROM resolution_contracts rc

            JOIN incident_categories c
                ON rc.category_id = c.category_id

            WHERE rc.contract_version_id = %s
            """,
            (data.contract_version_id,)
        )

        contract = cursor.fetchone()

        if contract is None:

            raise InvestigationError(
                "Contract version not found",
                404
            )

        if (
            contract["asset_id"] != ticket["asset_id"]
            or contract["category_id"]
            != ticket["suggested_category_id"]
            or contract["category_code"]
            != profile["category_code"]
            or contract["contract_code"]
            != profile["contract_code"]
        ):

            raise InvestigationError(
                "Contract does not match ticket and recovery profile",
                422
            )

        # Preserve the provisionally selected contract version
        provisional_id = ticket[
            "provisional_contract_version_id"
        ]

        if provisional_id is not None:

            if data.contract_version_id != provisional_id:

                raise InvestigationError(
                    "Selected contract differs from provisional contract",
                    409
                )

        else:

            # Without a provisional version, select the latest
            # version of the applicable contract family
            cursor.execute(
                """
                SELECT MAX(version_number) AS latest_version
                FROM resolution_contracts
                WHERE contract_code = %s AND asset_id = %s AND category_id = %s
                """,
                (contract["contract_code"], ticket["asset_id"], contract["category_id"])
            )

            latest = cursor.fetchone()["latest_version"]

            if contract["version_number"] != latest:

                raise InvestigationError(
                    "Latest applicable contract is required",
                    409
                )

        # Retrieve diagnostic evidence from this ticket only
        cursor.execute(
            """
            SELECT
                diagnostic_id,
                test_function,
                parameters_snapshot,
                observed_result,
                status
            FROM diagnostic_results
            WHERE diagnostic_id = %s
                AND ticket_id = %s
            """,
            (data.diagnostic_id, ticket_id)
        )

        evidence = cursor.fetchone()

        if evidence is None:

            raise InvestigationError(
                "Diagnostic evidence not found for this ticket",
                404
            )

        evidence["parameters_snapshot"] = decode_json(
            evidence["parameters_snapshot"]
        )

        evidence["observed_result"] = decode_json(
            evidence["observed_result"]
        )

        snapshot = evidence["parameters_snapshot"]

        if (
            snapshot.get("asset_id") != ticket["asset_id"]
            or snapshot.get("category_code")
            != profile["category_code"]
        ):

            raise InvestigationError(
                "Diagnostic evidence does not match ticket context",
                422
            )

        definition = decode_json(
            contract["contract_definition"]
        )

        # Bind approved values to contract parameters
        try:

            mapping = current_mapping(cursor, ticket["reported_by"], ticket["asset_id"], lock=True)
            parameters = bind_parameters(
                data.profile_key,
                definition,
                evidence, ticket, mapping
            )

        except ValueError as error:

            raise InvestigationError(
                str(error),
                422
            )

        # Preserve the source of the investigation requirements
        parameters["_investigation"] = {
            "profile_key": data.profile_key,
            "diagnostic_id": data.diagnostic_id,
            "binding": binding(ticket, mapping, contract),
            "confirmed_by": user["user_id"]
        }

        try:
            incident_checks(ticket, mapping, contract, definition, parameters)
        except ValueError as error:
            raise InvestigationError(str(error), 422) from error

        cursor.execute(
            """
            UPDATE tickets

            SET root_cause = %s,
                confirmed_category_id = %s,
                confirmed_contract_version_id = %s,
                ticket_parameters = %s

            WHERE ticket_id = %s
            """,
            (
                data.root_cause,
                contract["category_id"],
                data.contract_version_id,
                json.dumps(parameters),
                ticket_id
            )
        )

        result = load_ticket(
            cursor,
            ticket_id,
            user
        )

        activity_repository.record_event(
            cursor,
            ticket_id,
            user["user_id"],
            "INVESTIGATION_CONFIRMED",
            "investigation",
            "Root cause and recovery requirements confirmed",
            {
                "contract_version_id": data.contract_version_id,
                "diagnostic_id": data.diagnostic_id,
                "profile_key": data.profile_key
            }
        )

        connection.commit()

        return result

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def read_investigation(ticket_id, user):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        return load_ticket(
            cursor,
            ticket_id,
            user
        )

    finally:
        cursor.close()
        connection.close()
