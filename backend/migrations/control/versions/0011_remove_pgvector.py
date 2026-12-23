"""Removes the unused pgvector embedding columns and the extension.

Tenant migration 0023 used to add `embedding vector(1536)` to tickets and
documents for a semantic search feature that was never built. This drops
those columns in every schema that has them, then drops the `vector`
extension. The extension stays when something else in the database
depends on it, or when the role lacks the privilege to drop it.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-23
"""
from __future__ import annotations

import logging
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

logger = logging.getLogger("alembic.runtime.migration")


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            """
            SELECT table_schema, table_name
            FROM information_schema.columns
            WHERE column_name = 'embedding'
              AND udt_name = 'vector'
              AND table_name IN ('tickets', 'documents')
            """
        )
    ).fetchall()
    for schema, table in rows:
        bind.execute(sa.text(f'ALTER TABLE "{schema}"."{table}" DROP COLUMN IF EXISTS embedding'))

    has_extension = bind.execute(sa.text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")).first()
    if has_extension:
        try:
            with bind.begin_nested():
                bind.execute(sa.text("DROP EXTENSION vector"))
        except sa.exc.DBAPIError as exc:
            logger.warning("Left the vector extension in place: %s", exc.orig)


def downgrade() -> None:
    pass
