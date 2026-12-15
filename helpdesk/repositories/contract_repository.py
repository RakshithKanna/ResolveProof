import json

from helpdesk.core.database import get_connection

from helpdesk.core.contract_catalog import build_definition


class ContractError(ValueError):

    def __init__(self, message, status_code):
        super().__init__(message)
        self.status_code = status_code


COLUMNS = """
    contract_version_id,
    contract_code,
    version_number,
    contract_name,
    category_id,
    asset_id,
    contract_definition,
    approved_by,
    approved_at
"""


def deserialize_contract(row):

    if row is None:
        return None

    definition = row["contract_definition"]

    if isinstance(definition, (str, bytes, bytearray)):
        row["contract_definition"] = json.loads(definition)

    return row


def create_contract(data, approved_by):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Validate the registered asset
        cursor.execute(
            """
            SELECT asset_id
            FROM assets
            WHERE asset_id = %s
                AND is_active = TRUE
            """,
            (data.asset_id,)
        )

        if cursor.fetchone() is None:
            raise ContractError(
                "Active asset not found",
                404
            )

        # Validate the incident category
        cursor.execute(
            """
            SELECT category_code
            FROM incident_categories
            WHERE category_id = %s
            """,
            (data.category_id,)
        )

        category = cursor.fetchone()

        if category is None:
            raise ContractError(
                "Incident category not found",
                404
            )

        # Retrieve the latest existing version
        cursor.execute(
            """
            SELECT
                version_number,
                category_id,
                asset_id
            FROM resolution_contracts
            WHERE contract_code = %s
            ORDER BY version_number DESC
            LIMIT 1
            """,
            (data.contract_code,)
        )

        latest = cursor.fetchone()

        if latest:

            if (
                latest["category_id"] != data.category_id
                or latest["asset_id"] != data.asset_id
            ):
                raise ContractError(
                    "Contract category and asset cannot change "
                    "between versions",
                    409
                )

            expected_version = latest["version_number"] + 1

        else:
            expected_version = 1

        if data.version_number != expected_version:
            raise ContractError(
                f"Expected version number {expected_version}",
                409
            )

        # Generate the complete contract definition
        try:
            definition = build_definition(
                category["category_code"],
                data.checks
            )

        except ValueError as error:
            raise ContractError(str(error), 422)

        # Insert a new immutable contract version
        cursor.execute(
            """
            INSERT INTO resolution_contracts (
                contract_code,
                version_number,
                contract_name,
                category_id,
                asset_id,
                contract_definition,
                approved_by,
                approved_at
            )
            VALUES (
                %s, %s, %s, %s,
                %s, %s, %s, CURRENT_TIMESTAMP
            )
            """,
            (
                data.contract_code,
                data.version_number,
                data.contract_name,
                data.category_id,
                data.asset_id,
                json.dumps(definition),
                approved_by
            )
        )

        contract_id = cursor.lastrowid

        cursor.execute(
            f"""
            SELECT {COLUMNS}
            FROM resolution_contracts
            WHERE contract_version_id = %s
            """,
            (contract_id,)
        )

        result = deserialize_contract(cursor.fetchone())

        connection.commit()

        return result

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def list_contracts():

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            f"""
            SELECT {COLUMNS}
            FROM resolution_contracts
            ORDER BY contract_code, version_number DESC
            """
        )

        return [
            deserialize_contract(row)
            for row in cursor.fetchall()
        ]

    finally:
        cursor.close()
        connection.close()


def get_contract(contract_version_id):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            f"""
            SELECT {COLUMNS}
            FROM resolution_contracts
            WHERE contract_version_id = %s
            """,
            (contract_version_id,)
        )

        return deserialize_contract(cursor.fetchone())

    finally:
        cursor.close()
        connection.close()