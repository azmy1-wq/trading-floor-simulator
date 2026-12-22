"""Add the permission to supervise the platform.

Revision ID: 0011
Revises: 0010
"""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO permissions (code, description) VALUES
        ('platform.supervise', 'See statistics, results of users, and delete saved simulations')
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r, permissions p
        WHERE r.name = 'administrator' AND p.code = 'platform.supervise'
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM role_permissions USING permissions
        WHERE permission_id = permissions.id AND code = 'platform.supervise'
    """)
    op.execute("DELETE FROM permissions WHERE code = 'platform.supervise'")
