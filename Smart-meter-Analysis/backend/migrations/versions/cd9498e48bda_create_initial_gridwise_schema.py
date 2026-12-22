"""Create the original GRIDWISE schema.

Revision ID: cd9498e48bda
Revises:
Create Date: 2026-12-20 15:25:50.449650
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "cd9498e48bda"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "feeders",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("feeder_code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=True),
        sa.Column("location", sa.String(length=150), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_feeders_feeder_code", "feeders", ["feeder_code"], unique=True)

    op.create_table(
        "meters",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("meter_id", sa.String(length=50), nullable=False),
        sa.Column("feeder_id", sa.Integer(), nullable=True),
        sa.Column("consumer_category", sa.String(length=50), nullable=True),
        sa.Column("location", sa.String(length=150), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("installed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["feeder_id"], ["feeders.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_meters_meter_id", "meters", ["meter_id"], unique=True)
    op.create_index("ix_meters_consumer_category", "meters", ["consumer_category"])

    op.create_table(
        "meter_readings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("meter_id", sa.String(length=50), nullable=False),
        sa.Column("timestamp", sa.DateTime(), nullable=False),
        sa.Column("energy_kwh", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("voltage", sa.Numeric(precision=10, scale=3), nullable=True),
        sa.Column("current", sa.Numeric(precision=10, scale=3), nullable=True),
        sa.Column("power_factor", sa.Numeric(precision=6, scale=4), nullable=True),
        sa.Column("feeder_id", sa.String(length=50), nullable=True),
        sa.Column("consumer_category", sa.String(length=50), nullable=True),
        sa.Column("is_synthetic_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["meter_id"], ["meters.meter_id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_meter_readings_meter_id", "meter_readings", ["meter_id"])
    op.create_index("ix_meter_readings_timestamp", "meter_readings", ["timestamp"])
    op.create_index(
        "ix_meter_reading_meter_timestamp",
        "meter_readings",
        ["meter_id", "timestamp"],
    )

    op.create_table(
        "anomaly_results",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("meter_id", sa.String(length=50), nullable=False),
        sa.Column("timestamp", sa.DateTime(), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("z_score", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["meter_id"], ["meters.meter_id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_anomaly_results_meter_id", "anomaly_results", ["meter_id"])
    op.create_index("ix_anomaly_results_timestamp", "anomaly_results", ["timestamp"])

    op.create_table(
        "consumer_segments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("meter_id", sa.String(length=50), nullable=False),
        sa.Column("cluster_id", sa.Integer(), nullable=False),
        sa.Column("segment_label", sa.String(length=100), nullable=False),
        sa.Column("profile_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["meter_id"], ["meters.meter_id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_consumer_segments_meter_id", "consumer_segments", ["meter_id"])

    op.create_table(
        "forecast_results",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("meter_id", sa.String(length=50), nullable=True),
        sa.Column("horizon", sa.String(length=20), nullable=False),
        sa.Column("predicted_value", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("timestamp", sa.DateTime(), nullable=False),
        sa.Column("mae", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("rmse", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("mape", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["meter_id"], ["meters.meter_id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "recommendations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("related_meter_or_feeder", sa.String(length=100), nullable=True),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("supporting_evidence", sa.Text(), nullable=True),
        sa.Column("suggested_next_action", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "dataset_imports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("record_count", sa.Integer(), nullable=False),
        sa.Column("valid_count", sa.Integer(), nullable=False),
        sa.Column("invalid_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("dataset_imports")
    op.drop_table("recommendations")
    op.drop_table("forecast_results")
    op.drop_index("ix_consumer_segments_meter_id", table_name="consumer_segments")
    op.drop_table("consumer_segments")
    op.drop_index("ix_anomaly_results_timestamp", table_name="anomaly_results")
    op.drop_index("ix_anomaly_results_meter_id", table_name="anomaly_results")
    op.drop_table("anomaly_results")
    op.drop_index("ix_meter_reading_meter_timestamp", table_name="meter_readings")
    op.drop_index("ix_meter_readings_timestamp", table_name="meter_readings")
    op.drop_index("ix_meter_readings_meter_id", table_name="meter_readings")
    op.drop_table("meter_readings")
    op.drop_index("ix_meters_consumer_category", table_name="meters")
    op.drop_index("ix_meters_meter_id", table_name="meters")
    op.drop_table("meters")
    op.drop_index("ix_feeders_feeder_code", table_name="feeders")
    op.drop_table("feeders")
