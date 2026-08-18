"""add_medicine_catalog_tables

Revision ID: c5c1ffc0b1e4
Revises: 20260728_0003
Create Date: 2026-08-18 07:26:12.514868
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c5c1ffc0b1e4"
down_revision: str | Sequence[str] | None = "20260728_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "dosage_forms",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_dosage_forms_name"), "dosage_forms", ["name"], unique=True)

    op.create_table(
        "generics",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_generics_name"), "generics", ["name"], unique=True)

    op.create_table(
        "manufacturers",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_manufacturers_name"), "manufacturers", ["name"], unique=True)

    op.create_table(
        "medicines",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("brand_name", sa.String(length=160), nullable=False),
        sa.Column("generic_id", sa.String(length=36), nullable=True),
        sa.Column("manufacturer_id", sa.String(length=36), nullable=True),
        sa.Column("dosage_form_id", sa.String(length=36), nullable=True),
        sa.Column("pack_size", sa.String(length=40), nullable=False),
        sa.Column("barcode", sa.String(length=80), nullable=True),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("mrp", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["dosage_form_id"],
            ["dosage_forms.id"],
        ),
        sa.ForeignKeyConstraint(
            ["generic_id"],
            ["generics.id"],
        ),
        sa.ForeignKeyConstraint(
            ["manufacturer_id"],
            ["manufacturers.id"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "barcode", name="uq_medicine_tenant_barcode"),
        sa.UniqueConstraint(
            "tenant_id",
            "brand_name",
            "dosage_form_id",
            "pack_size",
            name="uq_medicine_tenant_spec",
        ),
    )
    op.create_index(op.f("ix_medicines_barcode"), "medicines", ["barcode"], unique=False)
    op.create_index(op.f("ix_medicines_brand_name"), "medicines", ["brand_name"], unique=False)
    op.create_index(
        op.f("ix_medicines_dosage_form_id"), "medicines", ["dosage_form_id"], unique=False
    )
    op.create_index(op.f("ix_medicines_generic_id"), "medicines", ["generic_id"], unique=False)
    op.create_index(
        op.f("ix_medicines_manufacturer_id"), "medicines", ["manufacturer_id"], unique=False
    )
    op.create_index(op.f("ix_medicines_tenant_id"), "medicines", ["tenant_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_medicines_tenant_id"), table_name="medicines")
    op.drop_index(op.f("ix_medicines_manufacturer_id"), table_name="medicines")
    op.drop_index(op.f("ix_medicines_generic_id"), table_name="medicines")
    op.drop_index(op.f("ix_medicines_dosage_form_id"), table_name="medicines")
    op.drop_index(op.f("ix_medicines_brand_name"), table_name="medicines")
    op.drop_index(op.f("ix_medicines_barcode"), table_name="medicines")
    op.drop_table("medicines")
    op.drop_index(op.f("ix_manufacturers_name"), table_name="manufacturers")
    op.drop_table("manufacturers")
    op.drop_index(op.f("ix_generics_name"), table_name="generics")
    op.drop_table("generics")
    op.drop_index(op.f("ix_dosage_forms_name"), table_name="dosage_forms")
    op.drop_table("dosage_forms")
