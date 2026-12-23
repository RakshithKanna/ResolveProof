from contextlib import contextmanager

import mysql.connector

from helpdesk.core.database import get_connection
from helpdesk.repositories.activity_repository import record_event
from helpdesk.services.identity_service import MappingError, validate_identity


COLUMNS = """
    mapping_id, employee_id, asset_id, target_user_id, target_username,
    created_by, created_at, deactivated_by, deactivated_at
"""


@contextmanager
def transaction():
    connection = get_connection()
    try:
        with connection.cursor(dictionary=True, buffered=True) as cursor:
            yield cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def list_employees():
    with transaction() as cursor:
        cursor.execute("""
            SELECT user_id, username, full_name FROM users
            WHERE role = 'employee' AND is_active = TRUE ORDER BY username
        """)
        return cursor.fetchall()


def list_mappings(limit, offset):
    with transaction() as cursor:
        cursor.execute(f"""
            SELECT {COLUMNS} FROM employee_identity_mappings
            ORDER BY mapping_id DESC LIMIT %s OFFSET %s
        """, (limit, offset))
        return cursor.fetchall()


def context(cursor, employee_id, asset_id, lock=False):
    suffix = " FOR SHARE" if lock else ""
    cursor.execute("""
        SELECT username FROM users
        WHERE user_id = %s AND role = 'employee' AND is_active = TRUE
    """ + suffix, (employee_id,))
    employee = cursor.fetchone()
    if not employee:
        raise MappingError(422, "Active Helpdesk employee required")
    cursor.execute("""
        SELECT base_url FROM assets WHERE asset_id = %s AND is_active = TRUE
    """ + suffix, (asset_id,))
    asset = cursor.fetchone()
    if not asset:
        raise MappingError(422, "Active application required")
    return employee["username"], asset["base_url"]


def audit(cursor, actor_id, event, description, row):
    record_event(
        cursor, None, actor_id, event, "employee_identity_mappings", description,
        {key: row[key] for key in ("mapping_id", "employee_id", "asset_id", "target_user_id")}
    )


def create_mapping(employee_id, asset_id, target_user_id, actor_id):
    with transaction() as cursor:
        username, origin = context(cursor, employee_id, asset_id)

    # Never hold database locks while waiting for an external application.
    target_username = validate_identity(origin, target_user_id, username)
    with transaction() as cursor:
        if context(cursor, employee_id, asset_id, lock=True) != (username, origin):
            raise MappingError(409, "Employee or application changed during validation")
        try:
            cursor.execute("""
                INSERT INTO employee_identity_mappings
                    (employee_id, asset_id, target_origin, target_user_id,
                     target_username, created_by)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (employee_id, asset_id, origin, target_user_id, target_username, actor_id))
        except mysql.connector.IntegrityError as error:
            if error.errno == 1062:
                raise MappingError(409, "Employee or target already mapped for this application") from error
            raise
        cursor.execute(f"""
            SELECT {COLUMNS} FROM employee_identity_mappings WHERE mapping_id = %s
        """, (cursor.lastrowid,))
        row = cursor.fetchone()
        audit(cursor, actor_id, "IDENTITY_MAPPING_CREATED", "Employee identity linked", row)
        return row


def deactivate_mapping(mapping_id, actor_id):
    with transaction() as cursor:
        cursor.execute("""
            UPDATE employee_identity_mappings
            SET deactivated_at = CURRENT_TIMESTAMP(6), deactivated_by = %s
            WHERE mapping_id = %s AND deactivated_at IS NULL
        """, (actor_id, mapping_id))
        changed = cursor.rowcount
        cursor.execute(f"""
            SELECT {COLUMNS} FROM employee_identity_mappings WHERE mapping_id = %s
        """, (mapping_id,))
        row = cursor.fetchone()
        if not row:
            raise MappingError(404, "Mapping not found")
        if not changed:
            raise MappingError(409, "Mapping already inactive")
        audit(cursor, actor_id, "IDENTITY_MAPPING_DEACTIVATED", "Employee identity unlinked", row)
        return row


def current_mapping(cursor, employee_id, asset_id, lock=False):
    username, origin = context(cursor, employee_id, asset_id, lock)
    cursor.execute(f"""
        SELECT {COLUMNS}, target_origin FROM employee_identity_mappings
        WHERE employee_id = %s AND asset_id = %s
        ORDER BY deactivated_at IS NULL DESC, mapping_id DESC LIMIT 2
    """ + (" FOR SHARE" if lock else ""), (employee_id, asset_id))
    rows = cursor.fetchall()
    if not rows:
        raise MappingError(404, "No mapping recorded")
    row = rows[0]
    if row["deactivated_at"] is not None:
        raise MappingError(409, "Mapping is inactive")
    if len(rows) > 1 and rows[1]["deactivated_at"] is None:
        raise MappingError(409, "Ambiguous employee identity")
    if row["target_origin"] != origin or row["target_username"] != username:
        raise MappingError(409, "Employee or application has changed")
    return row


def resolve_identity(employee_id, asset_id):
    """Only return a currently validated mapping for this exact pair."""
    with transaction() as cursor:
        row = current_mapping(cursor, employee_id, asset_id)
    validate_identity(row["target_origin"], row["target_user_id"], row["target_username"])
    with transaction() as cursor:
        if current_mapping(cursor, employee_id, asset_id, lock=True) != row:
            raise MappingError(409, "Mapping changed during validation")
    row.pop("target_origin")
    return row
