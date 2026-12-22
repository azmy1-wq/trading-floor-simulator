"""Add insurance: contracts, pricing models, products, quotes and claims triangles.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

# Taylor and Ashe (1983): total payments by year of accident and years of delay.
TRIANGLE = [
    [357848, 1124788, 1735330, 2218270, 2745596, 3319994, 3466336, 3606286, 3833515, 3901463],
    [352118, 1236139, 2170033, 3353322, 3799067, 4120063, 4647867, 4914039, 5339085],
    [290507, 1292306, 2218525, 3235179, 3985995, 4132918, 4628910, 4909315],
    [310608, 1418858, 2195047, 3757447, 4029929, 4381982, 4588268],
    [443160, 1136350, 2128333, 2897821, 3402672, 3873311],
    [396132, 1333217, 2180715, 2985752, 3691712],
    [440832, 1288463, 2419861, 3483130],
    [359480, 1421128, 2864498],
    [376686, 1363294],
    [344014],
]


def upgrade() -> None:
    op.create_table(
        "actuarial_data",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("description", sa.String(length=300), nullable=False),
        sa.Column("contracts", sa.Integer(), nullable=False),
        sa.Column("claims", sa.Integer(), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("cells", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("claim_amounts", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_actuarial_data")),
    )
    op.create_table(
        "actuarial_models",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("data_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("tariff", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["data_id"],
            ["actuarial_data.id"],
            name=op.f("fk_actuarial_models_data_id_actuarial_data"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_actuarial_models_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_actuarial_models")),
    )
    op.create_index(
        op.f("ix_actuarial_models_user_id"), "actuarial_models", ["user_id"], unique=False
    )
    op.create_table(
        "claims_triangles",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("source", sa.String(length=300), nullable=False),
        sa.Column("first_year", sa.SmallInteger(), nullable=False),
        sa.Column("amounts", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_claims_triangles_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_claims_triangles")),
    )
    op.create_index(
        op.f("ix_claims_triangles_user_id"), "claims_triangles", ["user_id"], unique=False
    )
    op.create_table(
        "insurance_products",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("model_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("months", sa.SmallInteger(), nullable=False),
        sa.Column("deductible", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("coverage_limit", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("safety", sa.Numeric(precision=6, scale=5), nullable=False),
        sa.Column("expenses", sa.Numeric(precision=6, scale=5), nullable=False),
        sa.Column("profit", sa.Numeric(precision=6, scale=5), nullable=False),
        sa.ForeignKeyConstraint(
            ["model_id"],
            ["actuarial_models.id"],
            name=op.f("fk_insurance_products_model_id_actuarial_models"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_insurance_products_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_insurance_products")),
    )
    op.create_index(
        op.f("ix_insurance_products_user_id"), "insurance_products", ["user_id"], unique=False
    )
    op.create_table(
        "insurance_quotes",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("product_id", sa.BigInteger(), nullable=False),
        sa.Column("profile", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("terms", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("premium", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["insurance_products.id"],
            name=op.f("fk_insurance_quotes_product_id_insurance_products"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_insurance_quotes")),
    )
    op.create_index(
        op.f("ix_insurance_quotes_product_id"), "insurance_quotes", ["product_id"], unique=False
    )
    op.bulk_insert(
        sa.table(
            "claims_triangles",
            sa.column("name", sa.String),
            sa.column("source", sa.String),
            sa.column("first_year", sa.SmallInteger),
            sa.column("amounts", postgresql.JSONB),
        ),
        [
            {
                "name": "Published example",
                "source": "Taylor and Ashe (1983), the example used by Mack (1993). "
                "The real years are not published",
                "first_year": 1,
                "amounts": TRIANGLE,
            }
        ],
    )
    op.execute("""
        INSERT INTO permissions (code, description) VALUES
        ('actuarial.use', 'Price insurance contracts and estimate claims reserves')
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r, permissions p
        WHERE r.name IN ('administrator', 'user') AND p.code = 'actuarial.use'
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM role_permissions USING permissions
        WHERE permission_id = permissions.id AND code = 'actuarial.use'
    """)
    op.execute("DELETE FROM permissions WHERE code = 'actuarial.use'")
    op.execute("DELETE FROM jobs WHERE job_type = 'insurance.import'")
    op.drop_index(op.f("ix_insurance_quotes_product_id"), table_name="insurance_quotes")
    op.drop_table("insurance_quotes")
    op.drop_index(op.f("ix_insurance_products_user_id"), table_name="insurance_products")
    op.drop_table("insurance_products")
    op.drop_index(op.f("ix_claims_triangles_user_id"), table_name="claims_triangles")
    op.drop_table("claims_triangles")
    op.drop_index(op.f("ix_actuarial_models_user_id"), table_name="actuarial_models")
    op.drop_table("actuarial_models")
    op.drop_table("actuarial_data")
