"""add payload jsonb, registry_embeddings pgvector, and outbox_events

Revision ID: a8b9c0d1e2f3
Revises: 4693f2fbe418
Create Date: 2026-12-31 12:38:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from app.core.config import config

revision: str = "a8b9c0d1e2f3"
down_revision: str | Sequence[str] | None = "4693f2fbe418"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Enable pgvector, append payload JSONB columns, and create registry_embeddings + outbox_events."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.add_column(
        "destinations",
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        schema=SCHEMA,
    )
    op.add_column(
        "facilities",
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        schema=SCHEMA,
    )

    op.create_table(
        "registry_embeddings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("property_name", sa.String(length=120), nullable=False),
        sa.Column("embedding_type", sa.String(length=32), nullable=False),
        sa.Column("model_name", sa.String(length=100), nullable=False),
        sa.Column("embedding", Vector(config.EMBEDDING_DIMENSIONS), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_registry_embeddings")),
        sa.UniqueConstraint(
            "entity_type",
            "entity_id",
            "property_name",
            "embedding_type",
            name="uq_registry_embeddings_key",
        ),
        schema=SCHEMA,
    )
    op.create_index(
        op.f("ix_registry_embeddings_entity_type"),
        "registry_embeddings",
        ["entity_type"],
        schema=SCHEMA,
    )
    op.create_index(
        op.f("ix_registry_embeddings_entity_id"),
        "registry_embeddings",
        ["entity_id"],
        schema=SCHEMA,
    )
    op.create_index(
        op.f("ix_registry_embeddings_embedding_type"),
        "registry_embeddings",
        ["embedding_type"],
        schema=SCHEMA,
    )
    op.execute(
        f"CREATE INDEX IF NOT EXISTS ix_registry_embeddings_vector_hnsw "
        f'ON "{SCHEMA}".registry_embeddings USING hnsw (embedding vector_cosine_ops)'
    )

    op.create_table(
        "outbox_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("aggregate_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_outbox_events")),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_outbox_events_status_next_retry",
        "outbox_events",
        ["status", "next_retry_at"],
        schema=SCHEMA,
    )
    op.create_index(op.f("ix_outbox_events_event_type"), "outbox_events", ["event_type"], schema=SCHEMA)
    op.create_index(op.f("ix_outbox_events_aggregate_id"), "outbox_events", ["aggregate_id"], schema=SCHEMA)


def downgrade() -> None:
    """Drop outbox_events, registry_embeddings, and payload JSONB columns."""
    op.drop_index(op.f("ix_outbox_events_aggregate_id"), table_name="outbox_events", schema=SCHEMA)
    op.drop_index(op.f("ix_outbox_events_event_type"), table_name="outbox_events", schema=SCHEMA)
    op.drop_index("ix_outbox_events_status_next_retry", table_name="outbox_events", schema=SCHEMA)
    op.drop_table("outbox_events", schema=SCHEMA)

    op.execute(f'DROP INDEX IF EXISTS "{SCHEMA}".ix_registry_embeddings_vector_hnsw')
    op.drop_index(op.f("ix_registry_embeddings_embedding_type"), table_name="registry_embeddings", schema=SCHEMA)
    op.drop_index(op.f("ix_registry_embeddings_entity_id"), table_name="registry_embeddings", schema=SCHEMA)
    op.drop_index(op.f("ix_registry_embeddings_entity_type"), table_name="registry_embeddings", schema=SCHEMA)
    op.drop_table("registry_embeddings", schema=SCHEMA)

    op.drop_column("facilities", "payload", schema=SCHEMA)
    op.drop_column("destinations", "payload", schema=SCHEMA)
