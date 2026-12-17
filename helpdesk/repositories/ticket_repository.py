from helpdesk.core.database import get_connection
from helpdesk.repositories import activity_repository
from helpdesk.schemas.incident_scope import ReportedScope

from helpdesk.engines.classification_engine import (
    classify_incident
)


class AssetUnavailableError(ValueError):
    pass


class InvalidScopeError(ValueError):
    pass


class TicketNotFoundError(ValueError):
    pass


class TicketStateError(ValueError):
    pass


COLUMNS = """
    ticket_id,
    title,
    description,
    reported_by,
    asset_id,
    JSON_UNQUOTE(JSON_EXTRACT(incident_scope, '$.kind')) AS scope_kind,
    affected_resource_key,
    affected_operation,
    scope_revision,
    assigned_engineer_id,
    suggested_category_id,
    confirmed_category_id,
    provisional_contract_version_id,
    confirmed_contract_version_id,
    status,
    created_at,
    updated_at
"""


def ticket_with_scope(row):
    """Expose only the public selection, never internal JSON or inferred values."""
    if row is None:
        return None

    revision = row.pop("scope_revision")
    kind = row.pop("scope_kind")
    resource = row.pop("affected_resource_key")
    operation = row.pop("affected_operation")
    row["incident_scope"] = None if revision == 0 else {
        "kind": kind,
        "resource_key": resource,
        "operation": operation,
        "revision": revision
    }
    return row


def validate_asset(cursor, asset_id):

    cursor.execute(
        """
        SELECT asset_id, base_url
        FROM assets
        WHERE asset_id = %s
            AND is_active = TRUE
        FOR UPDATE
        """,
        (asset_id,)
    )

    asset = cursor.fetchone()
    if asset is None:
        raise AssetUnavailableError(
            "Active asset not found"
        )
    return asset


def load_classification_rules(cursor):

    cursor.execute(
        """
        SELECT category_id, keyword, priority
        FROM classification_rules
        WHERE is_active = TRUE
        ORDER BY priority DESC, rule_id
        """
    )

    return cursor.fetchall()


def select_provisional_contract(
    cursor,
    category_id,
    asset_id
):

    cursor.execute(
        """
        SELECT
            contract_version_id,
            contract_code,
            version_number
        FROM resolution_contracts
        WHERE category_id = %s
            AND asset_id = %s
        ORDER BY contract_code, version_number DESC
        """,
        (category_id, asset_id)
    )

    contracts = cursor.fetchall()

    latest_versions = {}

    for contract in contracts:

        latest_versions.setdefault(
            contract["contract_code"],
            contract["contract_version_id"]
        )

    # Avoid choosing arbitrarily between contract families
    if len(latest_versions) != 1:
        return None

    return next(iter(latest_versions.values()))


def select_engineer(cursor, category_id):

    cursor.execute(
        """
        SELECT
            u.user_id,
            COUNT(t.ticket_id) AS workload

        FROM users u

        JOIN engineer_specializations es
            ON u.user_id = es.engineer_id

        LEFT JOIN tickets t
            ON u.user_id = t.assigned_engineer_id
            AND t.status NOT IN (
                'VERIFIED_RESOLVED',
                'MANUALLY_RESOLVED'
            )

        WHERE u.role = 'engineer'
            AND u.is_active = TRUE
            AND es.category_id = %s

        GROUP BY u.user_id

        ORDER BY workload ASC, u.user_id ASC

        LIMIT 1
        """,
        (category_id,)
    )

    engineer = cursor.fetchone()

    if engineer is None:
        return None

    return engineer["user_id"]


def apply_initial_triage(
    cursor,
    ticket_id,
    title,
    description,
    asset_id
):

    rules = load_classification_rules(cursor)

    category_id = classify_incident(
        title,
        description,
        rules
    )

    contract_id = None
    engineer_id = None

    if category_id is not None:

        contract_id = select_provisional_contract(
            cursor,
            category_id,
            asset_id
        )

        engineer_id = select_engineer(
            cursor,
            category_id
        )

    status = (
        "ASSIGNED"
        if engineer_id is not None
        else "OPEN"
    )

    cursor.execute(
        """
        UPDATE tickets

        SET suggested_category_id = %s,
            provisional_contract_version_id = %s,
            assigned_engineer_id = %s,
            status = %s

        WHERE ticket_id = %s
        """,
        (
            category_id,
            contract_id,
            engineer_id,
            status,
            ticket_id
        )
    )

    activity_repository.record_event(
        cursor,
        ticket_id,
        None,
        "TICKET_TRIAGED",
        "classification",
        "Initial classification and assignment completed",
        {
            "category_id": category_id,
            "contract_version_id": contract_id,
            "assigned_engineer_id": engineer_id,
            "status": status
        }
    )

    if engineer_id is not None:

        activity_repository.notify(
            cursor,
            engineer_id,
            ticket_id,
            f"Ticket #{ticket_id} has been assigned to you."
        )

        activity_repository.notify_reporter(
            cursor,
            ticket_id,
            f"An engineer has been assigned to ticket #{ticket_id}."
        )


def create_ticket(
    title: str,
    description: str,
    asset_id: int,
    reported_by: int,
    incident_scope: ReportedScope | None = None
):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        asset = validate_asset(cursor, asset_id)
        event_details = {"asset_id": asset_id}
        if incident_scope is not None:
            try:
                incident_scope.validate_for_asset(asset["base_url"])
            except ValueError as error:
                raise InvalidScopeError(str(error)) from error
            event_details["incident_scope"] = {
                **incident_scope.model_dump(),
                "revision": 1
            }

        cursor.execute(
            """
            INSERT INTO tickets (
                title,
                description,
                reported_by,
                asset_id,
                status,
                ticket_parameters,
                affected_resource_key,
                affected_operation,
                incident_scope,
                scope_revision
            )
            VALUES (%s, %s, %s, %s, 'OPEN', %s, %s, %s, %s, %s)
            """,
            (
                title,
                description,
                reported_by,
                asset_id,
                "{}",
                incident_scope.resource_key if incident_scope else None,
                incident_scope.operation if incident_scope else None,
                incident_scope.model_dump_json() if incident_scope else None,
                1 if incident_scope else 0
            )
        )

        ticket_id = cursor.lastrowid

        activity_repository.record_event(
            cursor,
            ticket_id,
            reported_by,
            "TICKET_CREATED",
            "tickets",
            "Employee reported an incident",
            event_details
        )

        # Automatically classify and assign the incident
        apply_initial_triage(
            cursor,
            ticket_id,
            title,
            description,
            asset_id
        )

        cursor.execute(
            f"""
            SELECT {COLUMNS}
            FROM tickets
            WHERE ticket_id = %s
            """,
            (ticket_id,)
        )

        ticket = ticket_with_scope(cursor.fetchone())

        connection.commit()

        return ticket

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def classify_existing_ticket(ticket_id: int, requested_by: int):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute(
            f"""
            SELECT {COLUMNS}
            FROM tickets
            WHERE ticket_id = %s
            FOR UPDATE
            """,
            (ticket_id,)
        )

        ticket = cursor.fetchone()

        if ticket is None:
            raise TicketNotFoundError(
                "Ticket not found"
            )

        if (
            ticket["status"] != "OPEN"
            or ticket["assigned_engineer_id"] is not None
            or ticket["confirmed_category_id"] is not None
            or ticket["confirmed_contract_version_id"] is not None
        ):
            raise TicketStateError(
                "Only open, unassigned tickets "
                "can be automatically classified again"
            )

        validate_asset(
            cursor,
            ticket["asset_id"]
        )

        activity_repository.record_event(
            cursor,
            ticket_id,
            requested_by,
            "CLASSIFICATION_REQUESTED",
            "tickets",
            "Administrator requested ticket classification"
        )

        apply_initial_triage(
            cursor,
            ticket_id,
            ticket["title"],
            ticket["description"],
            ticket["asset_id"]
        )

        cursor.execute(
            f"""
            SELECT {COLUMNS}
            FROM tickets
            WHERE ticket_id = %s
            """,
            (ticket_id,)
        )

        result = ticket_with_scope(cursor.fetchone())

        connection.commit()

        return result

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

        return [ticket_with_scope(row) for row in cursor.fetchall()]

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

        return ticket_with_scope(cursor.fetchone())

    finally:
        cursor.close()
        connection.close()
