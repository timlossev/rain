"""Repeat counters on tickets, and indexes for busy syslog feeds.

A Repetition policy used to add a full comment (and notify watchers) for
every repeat event. Under a busy feed that's one comment and one email
per event on a single ticket. The ticket now keeps counters instead and
gets a summary comment at most once per interval (see
rain.modules.tickets.service.combine_event_into_ticket):

- repeat_count: repeats folded into this ticket in total.
- last_repeat_at: when the latest repeat arrived.
- repeats_since_comment: repeats not yet covered by a summary comment.
- last_repeat_comment_at: when the latest summary comment was posted.

Indexes: (ticket_type, title) backs the open-ticket lookup a Repetition
policy runs for every matching event, which otherwise scans the whole
table. (ticket_type, status) backs the open-ticket counts shown in the
sidebar on every page.

Revision ID: 0058
Revises: 0057
Create Date: 2026-12-24
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0058"
down_revision: Union[str, None] = "0057"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    schema = op.get_bind().get_execution_options()["schema_translate_map"][None]
    op.add_column("tickets", sa.Column("repeat_count", sa.Integer(), nullable=False, server_default="0"), schema=schema)
    op.add_column("tickets", sa.Column("last_repeat_at", sa.DateTime(timezone=True), nullable=True), schema=schema)
    op.add_column(
        "tickets", sa.Column("repeats_since_comment", sa.Integer(), nullable=False, server_default="0"), schema=schema
    )
    op.add_column("tickets", sa.Column("last_repeat_comment_at", sa.DateTime(timezone=True), nullable=True), schema=schema)
    op.create_index("ix_tickets_type_title", "tickets", ["ticket_type", "title"], schema=schema)
    op.create_index("ix_tickets_type_status", "tickets", ["ticket_type", "status"], schema=schema)


def downgrade() -> None:
    schema = op.get_bind().get_execution_options()["schema_translate_map"][None]
    op.drop_index("ix_tickets_type_status", table_name="tickets", schema=schema)
    op.drop_index("ix_tickets_type_title", table_name="tickets", schema=schema)
    for column in ("last_repeat_comment_at", "repeats_since_comment", "last_repeat_at", "repeat_count"):
        op.drop_column("tickets", column, schema=schema)
