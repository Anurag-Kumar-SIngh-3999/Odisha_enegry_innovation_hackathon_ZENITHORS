"""Expand RBAC and add scoped consumer and field records.

Revision ID: 20270110_expand_rbac
Revises: 20261220_users
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20270110_expand_rbac"
down_revision: Union[str, None] = "20261220_users"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.alter_column(
            "role",
            existing_type=sa.String(length=7),
            type_=sa.String(length=12),
            existing_nullable=False,
        )
        batch.drop_constraint("ck_users_role", type_="check")
        batch.create_check_constraint(
            "ck_users_role",
            "role IN ('ADMIN', 'ANALYST', 'OFFICER', 'CONSUMER', 'FIELD_PERSON')",
        )

    op.create_table(
        "consumer_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("consumer_number", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("consumer_number"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_consumer_profiles_user_id", "consumer_profiles", ["user_id"], unique=True)
    op.create_index(
        "ix_consumer_profiles_consumer_number",
        "consumer_profiles",
        ["consumer_number"],
        unique=True,
    )
    op.create_table(
        "consumer_meter_assignments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("consumer_id", sa.Integer(), nullable=False),
        sa.Column("meter_id", sa.String(length=50), nullable=False),
        sa.Column("assigned_by_user_id", sa.Integer(), nullable=False),
        sa.Column("linked_at", sa.DateTime(), nullable=False),
        sa.Column("unlinked_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["assigned_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["consumer_id"], ["consumer_profiles.id"]),
        sa.ForeignKeyConstraint(["meter_id"], ["meters.meter_id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "consumer_id",
            "meter_id",
            "linked_at",
            name="uq_consumer_meter_assignment_period",
        ),
    )
    op.create_index(
        "ix_consumer_meter_assignments_consumer_id",
        "consumer_meter_assignments",
        ["consumer_id"],
    )
    op.create_index(
        "ix_consumer_meter_assignments_meter_id",
        "consumer_meter_assignments",
        ["meter_id"],
    )
    op.create_index(
        "uq_consumer_meter_assignment_active_meter",
        "consumer_meter_assignments",
        ["meter_id"],
        unique=True,
        sqlite_where=sa.text("unlinked_at IS NULL"),
        postgresql_where=sa.text("unlinked_at IS NULL"),
    )
    with op.batch_alter_table("meters") as batch:
        batch.add_column(sa.Column("consumer_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "fk_meters_consumer_id_consumer_profiles",
            "consumer_profiles",
            ["consumer_id"],
            ["id"],
        )
    op.create_index("ix_meters_consumer_id", "meters", ["consumer_id"])

    op.create_table(
        "consumer_bills",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("consumer_id", sa.Integer(), nullable=False),
        sa.Column("bill_number", sa.String(length=50), nullable=False),
        sa.Column("billing_period_start", sa.DateTime(), nullable=False),
        sa.Column("billing_period_end", sa.DateTime(), nullable=False),
        sa.Column("amount_due", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("amount_paid", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("due_date", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["consumer_id"], ["consumer_profiles.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "consumer_id",
            "bill_number",
            name="uq_consumer_bills_consumer_number",
        ),
    )
    op.create_index("ix_consumer_bills_consumer_id", "consumer_bills", ["consumer_id"])

    op.create_table(
        "field_staff_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("staff_number", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("staff_number"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_field_staff_profiles_user_id", "field_staff_profiles", ["user_id"], unique=True)
    op.create_index(
        "ix_field_staff_profiles_staff_number",
        "field_staff_profiles",
        ["staff_number"],
        unique=True,
    )
    op.create_table(
        "field_meter_assignments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("field_staff_id", sa.Integer(), nullable=False),
        sa.Column("meter_id", sa.String(length=50), nullable=False),
        sa.Column("assigned_by_user_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["assigned_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["field_staff_id"], ["field_staff_profiles.id"]),
        sa.ForeignKeyConstraint(["meter_id"], ["meters.meter_id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("field_staff_id", "meter_id", name="uq_field_meter_assignment"),
    )
    op.create_index("ix_field_meter_assignments_field_staff_id", "field_meter_assignments", ["field_staff_id"])
    op.create_index("ix_field_meter_assignments_meter_id", "field_meter_assignments", ["meter_id"])

    op.create_table(
        "inspection_tasks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("field_staff_id", sa.Integer(), nullable=False),
        sa.Column("meter_id", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("due_date", sa.DateTime(), nullable=True),
        sa.Column("observations", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["field_staff_id"], ["field_staff_profiles.id"]),
        sa.ForeignKeyConstraint(["meter_id"], ["meters.meter_id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inspection_tasks_field_staff_id", "inspection_tasks", ["field_staff_id"])
    op.create_index("ix_inspection_tasks_meter_id", "inspection_tasks", ["meter_id"])

    op.create_table(
        "meter_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("meter_id", sa.String(length=50), nullable=False),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["meter_id"], ["meters.meter_id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_meter_events_meter_id", "meter_events", ["meter_id"])
    op.create_index("ix_meter_events_occurred_at", "meter_events", ["occurred_at"])

    op.create_table(
        "power_failure_reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("field_staff_id", sa.Integer(), nullable=True),
        sa.Column("meter_id", sa.String(length=50), nullable=False),
        sa.Column("reported_by_user_id", sa.Integer(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("reported_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["field_staff_id"], ["field_staff_profiles.id"]),
        sa.ForeignKeyConstraint(["meter_id"], ["meters.meter_id"]),
        sa.ForeignKeyConstraint(["reported_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_power_failure_reports_field_staff_id",
        "power_failure_reports",
        ["field_staff_id"],
    )
    op.create_index("ix_power_failure_reports_meter_id", "power_failure_reports", ["meter_id"])

    op.create_table(
        "field_activity_reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("field_staff_id", sa.Integer(), nullable=True),
        sa.Column("meter_id", sa.String(length=50), nullable=True),
        sa.Column("submitted_by_user_id", sa.Integer(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["field_staff_id"], ["field_staff_profiles.id"]),
        sa.ForeignKeyConstraint(["meter_id"], ["meters.meter_id"]),
        sa.ForeignKeyConstraint(["submitted_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_field_activity_reports_field_staff_id",
        "field_activity_reports",
        ["field_staff_id"],
    )
    op.create_index("ix_field_activity_reports_meter_id", "field_activity_reports", ["meter_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("resource_type", sa.String(length=80), nullable=False),
        sa.Column("resource_id", sa.String(length=100), nullable=False),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_actor_user_id", "audit_logs", ["actor_user_id"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])

    with op.batch_alter_table("recommendations") as batch:
        batch.add_column(sa.Column("consumer_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "fk_recommendations_consumer_id_consumer_profiles",
            "consumer_profiles",
            ["consumer_id"],
            ["id"],
        )
    op.create_index("ix_recommendations_consumer_id", "recommendations", ["consumer_id"])

    with op.batch_alter_table("anomaly_results") as batch:
        batch.add_column(sa.Column("recorded_consumption", sa.Numeric(12, 4), nullable=True))
        batch.add_column(sa.Column("expected_consumption", sa.Numeric(12, 4), nullable=True))
    with op.batch_alter_table("consumer_segments") as batch:
        batch.add_column(sa.Column("average_daily_consumption", sa.Numeric(12, 4), nullable=True))
        batch.add_column(sa.Column("peak_consumption", sa.Numeric(12, 4), nullable=True))
        batch.add_column(sa.Column("night_consumption", sa.Numeric(12, 4), nullable=True))
        batch.add_column(sa.Column("consumption_variability", sa.Numeric(12, 4), nullable=True))
        batch.add_column(sa.Column("peak_to_average_ratio", sa.Numeric(12, 4), nullable=True))
    with op.batch_alter_table("forecast_results") as batch:
        batch.add_column(sa.Column("actual_value", sa.Numeric(12, 4), nullable=True))
        batch.add_column(
            sa.Column("is_future", sa.Boolean(), nullable=False, server_default=sa.true())
        )
        batch.add_column(sa.Column("baseline_mae", sa.Numeric(12, 4), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    new_role_count = bind.execute(
        sa.text("SELECT COUNT(*) FROM users WHERE role IN ('CONSUMER', 'FIELD_PERSON')")
    ).scalar_one()
    if new_role_count:
        raise RuntimeError("Cannot downgrade while CONSUMER or FIELD_PERSON accounts exist.")

    op.drop_index("ix_recommendations_consumer_id", table_name="recommendations")
    with op.batch_alter_table("recommendations") as batch:
        batch.drop_constraint("fk_recommendations_consumer_id_consumer_profiles", type_="foreignkey")
        batch.drop_column("consumer_id")
    with op.batch_alter_table("forecast_results") as batch:
        batch.drop_column("baseline_mae")
        batch.drop_column("is_future")
        batch.drop_column("actual_value")
    with op.batch_alter_table("consumer_segments") as batch:
        batch.drop_column("peak_to_average_ratio")
        batch.drop_column("consumption_variability")
        batch.drop_column("night_consumption")
        batch.drop_column("peak_consumption")
        batch.drop_column("average_daily_consumption")
    with op.batch_alter_table("anomaly_results") as batch:
        batch.drop_column("expected_consumption")
        batch.drop_column("recorded_consumption")

    op.drop_index("ix_audit_logs_created_at", table_name="audit_logs")
    op.drop_index("ix_audit_logs_actor_user_id", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index("ix_field_activity_reports_meter_id", table_name="field_activity_reports")
    op.drop_index(
        "ix_field_activity_reports_field_staff_id",
        table_name="field_activity_reports",
    )
    op.drop_table("field_activity_reports")
    op.drop_index("ix_power_failure_reports_meter_id", table_name="power_failure_reports")
    op.drop_index(
        "ix_power_failure_reports_field_staff_id",
        table_name="power_failure_reports",
    )
    op.drop_table("power_failure_reports")
    op.drop_index("ix_meter_events_occurred_at", table_name="meter_events")
    op.drop_index("ix_meter_events_meter_id", table_name="meter_events")
    op.drop_table("meter_events")
    op.drop_index("ix_inspection_tasks_meter_id", table_name="inspection_tasks")
    op.drop_index("ix_inspection_tasks_field_staff_id", table_name="inspection_tasks")
    op.drop_table("inspection_tasks")
    op.drop_index("ix_field_meter_assignments_meter_id", table_name="field_meter_assignments")
    op.drop_index(
        "ix_field_meter_assignments_field_staff_id",
        table_name="field_meter_assignments",
    )
    op.drop_table("field_meter_assignments")
    op.drop_index(
        "ix_field_staff_profiles_staff_number",
        table_name="field_staff_profiles",
    )
    op.drop_index("ix_field_staff_profiles_user_id", table_name="field_staff_profiles")
    op.drop_table("field_staff_profiles")
    op.drop_index("ix_consumer_bills_consumer_id", table_name="consumer_bills")
    op.drop_table("consumer_bills")
    op.drop_index(
        "ix_consumer_meter_assignments_meter_id",
        table_name="consumer_meter_assignments",
    )
    op.drop_index(
        "uq_consumer_meter_assignment_active_meter",
        table_name="consumer_meter_assignments",
    )
    op.drop_index(
        "ix_consumer_meter_assignments_consumer_id",
        table_name="consumer_meter_assignments",
    )
    op.drop_table("consumer_meter_assignments")
    op.drop_index("ix_meters_consumer_id", table_name="meters")
    with op.batch_alter_table("meters") as batch:
        batch.drop_constraint("fk_meters_consumer_id_consumer_profiles", type_="foreignkey")
        batch.drop_column("consumer_id")
    op.drop_index(
        "ix_consumer_profiles_consumer_number",
        table_name="consumer_profiles",
    )
    op.drop_index("ix_consumer_profiles_user_id", table_name="consumer_profiles")
    op.drop_table("consumer_profiles")

    with op.batch_alter_table("users") as batch:
        batch.drop_constraint("ck_users_role", type_="check")
        batch.alter_column(
            "role",
            existing_type=sa.String(length=12),
            type_=sa.String(length=7),
            existing_nullable=False,
        )
        batch.create_check_constraint(
            "ck_users_role",
            "role IN ('ADMIN', 'ANALYST', 'OFFICER')",
        )
