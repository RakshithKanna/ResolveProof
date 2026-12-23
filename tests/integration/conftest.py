import pytest


@pytest.fixture
def scoped_employee():
    """Attach a synthetic target with a deliberately different ID inside the test transaction."""
    def setup(connection, ticket_id, resource="salary_records"):
        with connection.cursor() as cursor:
            cursor.execute("""UPDATE tickets SET scope_revision=1, affected_resource_key=%s,
                affected_operation='READ', incident_scope=JSON_OBJECT(
                'kind','RESOURCE','resource_key',%s,'operation','READ') WHERE ticket_id=%s""",
                (resource, resource, ticket_id))
            cursor.execute("""SELECT mapping_id FROM employee_identity_mappings
                WHERE target_user_id=42 AND deactivated_at IS NULL""")
            row = cursor.fetchone()
            if row:
                return row[0]
            cursor.execute("""INSERT INTO employee_identity_mappings
                (employee_id,asset_id,target_origin,target_user_id,target_username,created_by)
                SELECT reported_by,asset_id,base_url,42,'priya',
                (SELECT user_id FROM users WHERE username='helpdesk_admin')
                FROM tickets JOIN assets USING(asset_id) WHERE ticket_id=%s""", (ticket_id,))
            return cursor.lastrowid
    return setup
