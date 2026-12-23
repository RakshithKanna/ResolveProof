import json

from helpdesk.core.database import get_connection

from helpdesk.repositories.investigation_repository import (
    load_ticket,
    InvestigationError
)

from helpdesk.repositories import activity_repository

from helpdesk.engines import verification_executor
from helpdesk.engines.coverage import incident_checks, validate_results
from helpdesk.repositories.identity_repository import current_mapping

from helpdesk.engines.verification_engine import (
    decide_outcome
)


ATTEMPT_COLUMNS = """
    attempt_id,
    ticket_id,
    contract_version_id,
    action_id,
    initiated_by,
    attempt_number,
    parameters_snapshot,
    outcome,
    decision_reason,
    started_at,
    completed_at
"""


RESULT_COLUMNS = """
    result_id,
    attempt_id,
    test_key,
    test_name,
    test_function,
    test_type,
    expected_result,
    actual_result,
    is_mandatory,
    status,
    error_message,
    executed_at
"""


ALLOWED_STATES = {
    "PENDING_VERIFICATION",
    "EVIDENCE_REQUIRED"
}


def decode_json(value):

    if isinstance(value, (str, bytes, bytearray)):
        return json.loads(value)

    return value


def deserialize_attempt(attempt):

    attempt["parameters_snapshot"] = decode_json(
        attempt["parameters_snapshot"]
    )

    return attempt


def deserialize_result(result):

    for field in ("expected_result", "actual_result"):

        result[field] = decode_json(
            result[field]
        )

    return result


def load_attempt(cursor, ticket_id, attempt_id):

    cursor.execute(
        f"""
        SELECT {ATTEMPT_COLUMNS}
        FROM verification_attempts
        WHERE attempt_id = %s
            AND ticket_id = %s
        """,
        (attempt_id, ticket_id)
    )

    attempt = cursor.fetchone()

    if attempt is None:

        raise InvestigationError(
            "Verification attempt not found",
            404
        )

    cursor.execute(
        f"""
        SELECT {RESULT_COLUMNS}
        FROM verification_results
        WHERE attempt_id = %s
        ORDER BY result_id
        """,
        (attempt_id,)
    )

    results = cursor.fetchall()

    return {
        "attempt": deserialize_attempt(attempt),
        "results": [
            deserialize_result(result)
            for result in results
        ]
    }


def load_verification_context(cursor, ticket):

    if ticket["status"] not in ALLOWED_STATES:

        raise InvestigationError(
            "Ticket is not ready for verification",
            409
        )

    if (
        ticket["confirmed_category_id"] is None
        or ticket["confirmed_contract_version_id"] is None
        or not ticket["root_cause"]
        or not ticket["ticket_parameters"]
    ):

        raise InvestigationError(
            "Confirmed investigation is required",
            409
        )

    # Load the registered application

    cursor.execute(
        """
        SELECT base_url
        FROM assets
        WHERE asset_id = %s
            AND is_active = TRUE
        """,
        (ticket["asset_id"],)
    )

    asset = cursor.fetchone()

    if asset is None:

        raise InvestigationError(
            "Active asset not found",
            404
        )

    if asset["base_url"] != verification_executor.APPROVED_BASE_URL:

        raise InvestigationError(
            "Unapproved verification target",
            409
        )

    # Load the exact confirmed contract version

    cursor.execute(
        """
        SELECT
            rc.contract_version_id,
            rc.contract_definition, rc.contract_code, rc.asset_id, rc.category_id,
            c.category_code

        FROM resolution_contracts rc

        JOIN incident_categories c
            ON rc.category_id = c.category_id

        WHERE rc.contract_version_id = %s
            AND rc.category_id = %s
            AND rc.asset_id = %s
        """,
        (
            ticket["confirmed_contract_version_id"],
            ticket["confirmed_category_id"],
            ticket["asset_id"]
        )
    )

    contract = cursor.fetchone()

    if contract is None:

        raise InvestigationError(
            "Confirmed contract is invalid",
            409
        )

    # Find the most recent recorded corrective action

    cursor.execute(
        """
        SELECT action_id, engineer_id
        FROM corrective_actions
        WHERE ticket_id = %s
        ORDER BY action_id DESC
        LIMIT 1
        """,
        (ticket["ticket_id"],)
    )

    action = cursor.fetchone()

    if action is None:

        raise InvestigationError(
            "Recorded corrective action is required",
            409
        )

    # Ensure a previously failed repair is not simply
    # submitted again without a new corrective action.

    cursor.execute(
        """
        SELECT action_id, outcome
        FROM verification_attempts
        WHERE ticket_id = %s
        ORDER BY attempt_number DESC
        LIMIT 1
        """,
        (ticket["ticket_id"],)
    )

    previous = cursor.fetchone()

    if previous is not None:

        if previous["outcome"] == "RUNNING":

            raise InvestigationError(
                "Verification is already in progress",
                409
            )

        if (
            previous["action_id"] == action["action_id"]
            and previous["outcome"] in ("FAILED", "PASSED")
        ):

            raise InvestigationError(
                "A new corrective action is required",
                409
            )

    return {
        "base_url": asset["base_url"],
        "contract": contract,
        "contract_definition": decode_json(
            contract["contract_definition"]
        ),
        "contract_version_id": contract[
            "contract_version_id"
        ],
        "action_id": action["action_id"]
    }


def save_result(cursor, attempt_id, result):

    cursor.execute(
        """
        INSERT INTO verification_results (
            attempt_id,
            test_key,
            test_name,
            test_function,
            test_type,
            expected_result,
            actual_result,
            is_mandatory,
            status,
            error_message
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s
        )
        """,
        (
            attempt_id,
            result["test_key"],
            result["test_name"],
            result["test_function"],
            result["test_type"],
            json.dumps(result["expected_result"]),
            json.dumps(result["actual_result"]),
            result["is_mandatory"],
            result["status"],
            result["error_message"]
        )
    )


def run_verification(ticket_id, user):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        # Lock the ticket to prevent simultaneous
        # verification or corrective action submission.

        ticket = load_ticket(
            cursor,
            ticket_id,
            user,
            lock=True,
            write=True
        )

        context = load_verification_context(
            cursor,
            ticket
        )

        # Prepare and validate the confirmed contract.

        try:

            mapping = current_mapping(cursor, ticket["reported_by"], ticket["asset_id"], lock=True)
            checks = incident_checks(ticket, mapping, context["contract"],
                                     context["contract_definition"], ticket["ticket_parameters"])
        except ValueError as error:
            raise InvestigationError("Cannot verify this incident. " + str(error), 409) from error

        # Generate the next attempt number.

        cursor.execute(
            """
            SELECT COALESCE(MAX(attempt_number), 0)
                AS last_attempt
            FROM verification_attempts
            WHERE ticket_id = %s
            """,
            (ticket_id,)
        )

        attempt_number = (
            cursor.fetchone()["last_attempt"] + 1
        )

        # Record the attempt and its requirements.

        cursor.execute(
            """
            INSERT INTO verification_attempts (
                ticket_id,
                contract_version_id,
                action_id,
                initiated_by,
                attempt_number,
                parameters_snapshot,
                outcome
            )
            VALUES (
                %s, %s, %s, %s,
                %s, %s, 'RUNNING'
            )
            """,
            (
                ticket_id,
                context["contract_version_id"],
                context["action_id"],
                user["user_id"],
                attempt_number,
                json.dumps(ticket["ticket_parameters"])
            )
        )

        attempt_id = cursor.lastrowid

        activity_repository.record_event(
            cursor,
            ticket_id,
            user["user_id"],
            "VERIFICATION_STARTED",
            "verification",
            "Engineer initiated automated verification",
            {
                "attempt_id": attempt_id,
                "attempt_number": attempt_number,
                "action_id": context["action_id"]
            }
        )

        # Execute actual Company Lab verification checks.

        results = verification_executor.execute_checks(
            context["base_url"],
            checks
        )

        # Calculate the overall decision.

        validate_results(checks, results)
        decision = decide_outcome(
            checks,
            results
        )

        # Persist every individual verification result.

        for result in results:

            save_result(
                cursor,
                attempt_id,
                result
            )

        # Complete the verification attempt.

        cursor.execute(
            """
            UPDATE verification_attempts
            SET outcome = %s,
                decision_reason = %s,
                completed_at = CURRENT_TIMESTAMP
            WHERE attempt_id = %s
                AND outcome = 'RUNNING'
            """,
            (
                decision["outcome"],
                decision["decision_reason"],
                attempt_id
            )
        )

        # Only the verification workflow determines
        # the resulting ticket status.

        cursor.execute(
            """
            UPDATE tickets
            SET status = %s
            WHERE ticket_id = %s
            """,
            (
                decision["ticket_status"],
                ticket_id
            )
        )

        # Record the system-generated decision.

        activity_repository.record_event(
            cursor,
            ticket_id,
            None,
            "VERIFICATION_COMPLETED",
            "verification",
            "Automated verification completed",
            {
                "attempt_id": attempt_id,
                "outcome": decision["outcome"],
                "ticket_status": decision["ticket_status"],
                "passed_checks": sum(
                    item["status"] == "PASSED"
                    for item in results
                ),
                "failed_checks": sum(
                    item["status"] == "FAILED"
                    for item in results
                ),
                "inconclusive_checks": sum(
                    item["status"] == "INCONCLUSIVE"
                    for item in results
                )
            }
        )

        messages = {
            "PASSED":
                f"Ticket #{ticket_id} has been verified and resolved.",

            "FAILED":
                f"Verification failed for ticket #{ticket_id}. "
                "Further corrective action is required.",

            "INCONCLUSIVE":
                f"Verification of ticket #{ticket_id} requires "
                "additional evidence."
        }

        message = messages[decision["outcome"]]

        activity_repository.notify_reporter(
            cursor,
            ticket_id,
            message
        )

        activity_repository.notify(
            cursor,
            ticket["assigned_engineer_id"],
            ticket_id,
            message
        )

        # Retrieve the complete verification report.

        report = load_attempt(
            cursor,
            ticket_id,
            attempt_id
        )

        connection.commit()

        return report

    except Exception:

        connection.rollback()
        raise

    finally:

        cursor.close()
        connection.close()


def list_attempts(
    ticket_id,
    user,
    limit=50,
    offset=0
):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        load_ticket(
            cursor,
            ticket_id,
            user
        )

        cursor.execute(
            f"""
            SELECT {ATTEMPT_COLUMNS}
            FROM verification_attempts
            WHERE ticket_id = %s
            ORDER BY attempt_number DESC
            LIMIT %s OFFSET %s
            """,
            (ticket_id, limit, offset)
        )

        return [
            deserialize_attempt(attempt)
            for attempt in cursor.fetchall()
        ]

    finally:

        cursor.close()
        connection.close()


def read_attempt(ticket_id, attempt_id, user):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        load_ticket(
            cursor,
            ticket_id,
            user
        )

        return load_attempt(
            cursor,
            ticket_id,
            attempt_id
        )

    finally:

        cursor.close()
        connection.close()