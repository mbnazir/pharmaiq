"""Device identity and database tenant-boundary constraints.

Revision ID: 20260728_0003
Revises: 20260723_0002
Create Date: 2026-07-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260728_0003"
down_revision: str | None = "20260723_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def timestamp_columns() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    ]


def upgrade() -> None:
    with op.batch_alter_table("branches") as batch_op:
        batch_op.create_unique_constraint("uq_branch_id_tenant", ["id", "tenant_id"])
    with op.batch_alter_table("users") as batch_op:
        batch_op.create_unique_constraint("uq_user_id_tenant", ["id", "tenant_id"])
        batch_op.create_foreign_key(
            "fk_user_branch_tenant",
            "branches",
            ["branch_id", "tenant_id"],
            ["id", "tenant_id"],
        )

    op.create_table(
        "devices",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("branch_id", sa.String(36), nullable=False),
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("platform", sa.String(40), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        *timestamp_columns(),
        sa.ForeignKeyConstraint(
            ["branch_id", "tenant_id"],
            ["branches.id", "branches.tenant_id"],
            name="fk_device_branch_tenant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id", "tenant_id"],
            ["users.id", "users.tenant_id"],
            name="fk_device_user_tenant",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("tenant_id", "name", name="uq_device_tenant_name"),
    )
    op.create_index("ix_devices_tenant_id", "devices", ["tenant_id"])
    op.create_index("ix_devices_branch_id", "devices", ["branch_id"])
    op.create_index("ix_devices_user_id", "devices", ["user_id"])

    op.create_table(
        "device_credentials",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "device_id",
            sa.String(36),
            sa.ForeignKey("devices.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("secret_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("secret_hash"),
    )
    op.create_index("ix_device_credentials_device_id", "device_credentials", ["device_id"])
    op.create_index("ix_device_credentials_secret_hash", "device_credentials", ["secret_hash"])
    op.create_index(
        "uq_device_credentials_active",
        "device_credentials",
        ["device_id"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"),
        sqlite_where=sa.text("revoked_at IS NULL"),
    )

    with op.batch_alter_table("refresh_tokens") as batch_op:
        batch_op.add_column(sa.Column("device_id", sa.String(36), nullable=True))
        batch_op.create_foreign_key(
            "fk_refresh_token_device",
            "devices",
            ["device_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_index("ix_refresh_tokens_device_id", ["device_id"])


def downgrade() -> None:
    with op.batch_alter_table("refresh_tokens") as batch_op:
        batch_op.drop_index("ix_refresh_tokens_device_id")
        batch_op.drop_constraint("fk_refresh_token_device", type_="foreignkey")
        batch_op.drop_column("device_id")
    op.drop_index("uq_device_credentials_active", table_name="device_credentials")
    op.drop_index("ix_device_credentials_secret_hash", table_name="device_credentials")
    op.drop_index("ix_device_credentials_device_id", table_name="device_credentials")
    op.drop_table("device_credentials")
    op.drop_index("ix_devices_user_id", table_name="devices")
    op.drop_index("ix_devices_branch_id", table_name="devices")
    op.drop_index("ix_devices_tenant_id", table_name="devices")
    op.drop_table("devices")
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint("fk_user_branch_tenant", type_="foreignkey")
        batch_op.drop_constraint("uq_user_id_tenant", type_="unique")
    with op.batch_alter_table("branches") as batch_op:
        batch_op.drop_constraint("uq_branch_id_tenant", type_="unique")
