"""AUT-266 cleanup residual cname on non company customers

Revision ID: 3f6024b77048
Revises: 2610c755b5ab
Create Date: 2026-12-23 14:10:28.778817

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3f6024b77048'
down_revision: Union[str, Sequence[str], None] = '2610c755b5ab'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Limpiar cname residual en clientes persona física (is_company = FALSE)."""
    op.execute("UPDATE customers SET cname = NULL WHERE is_company = FALSE AND cname IS NOT NULL")


def downgrade() -> None:
    """No-op: los valores residuales de cname eliminados no deben restaurarse."""
    pass
