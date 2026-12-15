from helpdesk.core.database import get_connection


def create_asset(
    asset_name: str,
    base_url: str,
    description: str | None
):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            INSERT INTO assets (
                asset_name,
                base_url,
                description,
                is_active
            )
            VALUES (%s, %s, %s, TRUE)
            """,
            (
                asset_name,
                base_url,
                description
            )
        )

        asset_id = cursor.lastrowid

        cursor.execute(
            """
            SELECT
                asset_id,
                asset_name,
                base_url,
                description,
                is_active
            FROM assets
            WHERE asset_id = %s
            """,
            (asset_id,)
        )

        asset = cursor.fetchone()

        connection.commit()

        return asset

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def list_assets(include_inactive: bool = False):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                asset_id,
                asset_name,
                base_url,
                description,
                is_active
            FROM assets
            WHERE (%s = TRUE OR is_active = TRUE)
            ORDER BY asset_name
            """,
            (include_inactive,)
        )

        return cursor.fetchall()

    finally:
        cursor.close()
        connection.close()


def get_asset(asset_id: int):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                asset_id,
                asset_name,
                base_url,
                description,
                is_active
            FROM assets
            WHERE asset_id = %s
            """,
            (asset_id,)
        )

        return cursor.fetchone()

    finally:
        cursor.close()
        connection.close()