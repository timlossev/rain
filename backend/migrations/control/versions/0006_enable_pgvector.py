"""Historical: once enabled the pgvector extension for reserved embedding
columns that nothing ever used. Migration 0011 removes both, so this
revision now does nothing and stays only to keep the chain intact.

Revision ID: 0006
Revises: 0005
Create Date: 2026-08-15

"""
from __future__ import annotations

from typing import Sequence, Union

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
