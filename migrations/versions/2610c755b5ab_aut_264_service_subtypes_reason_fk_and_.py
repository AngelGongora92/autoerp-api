"""AUT-264 service_subtypes_reason_fk_and_max_appointment_reasons

Revision ID: 2610c755b5ab
Revises: 36faf021fd55
Create Date: 2026-12-23 13:40:36.984499

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2610c755b5ab'
down_revision: Union[str, Sequence[str], None] = '36faf021fd55'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('company_settings', sa.Column('max_appointment_reasons', sa.Integer(), server_default='6', nullable=False))

    # Agregar reason_id como nullable primero para migrar cualquier subtipo existente vinculado desde service_reasons
    op.add_column('service_subtypes', sa.Column('reason_id', sa.Integer(), nullable=True))
    op.execute(
        """
        UPDATE service_subtypes st
        SET reason_id = sr.reason_id
        FROM service_reasons sr
        WHERE sr.subtype_id = st.subtype_id
        """
    )
    # Un subtipo no puede existir sin motivo padre; limpiar posibles huérfanos sin motivo asignado
    op.execute("UPDATE order_items SET subtype_id = NULL WHERE subtype_id IN (SELECT subtype_id FROM service_subtypes WHERE reason_id IS NULL)")
    op.execute("DELETE FROM service_subtypes WHERE reason_id IS NULL")

    op.alter_column('service_subtypes', 'reason_id', nullable=False)
    op.drop_constraint(op.f('fk_service_reasons_subtype_id'), 'service_reasons', type_='foreignkey')
    op.drop_column('service_reasons', 'subtype_id')
    op.drop_constraint(op.f('uq_service_subtypes_company_name'), 'service_subtypes', type_='unique')
    op.create_index(op.f('ix_service_subtypes_reason_id'), 'service_subtypes', ['reason_id'], unique=False)
    op.create_unique_constraint('uq_service_subtypes_reason_name', 'service_subtypes', ['reason_id', 'name'])
    op.create_foreign_key('fk_service_subtypes_reason_id', 'service_subtypes', 'service_reasons', ['reason_id'], ['reason_id'], ondelete='CASCADE')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('fk_service_subtypes_reason_id', 'service_subtypes', type_='foreignkey')
    op.drop_constraint('uq_service_subtypes_reason_name', 'service_subtypes', type_='unique')
    op.drop_index(op.f('ix_service_subtypes_reason_id'), table_name='service_subtypes')
    op.create_unique_constraint(op.f('uq_service_subtypes_company_name'), 'service_subtypes', ['company_id', 'name'], postgresql_nulls_not_distinct=False)
    op.drop_column('service_subtypes', 'reason_id')
    op.add_column('service_reasons', sa.Column('subtype_id', sa.INTEGER(), autoincrement=False, nullable=True))
    op.create_foreign_key(op.f('fk_service_reasons_subtype_id'), 'service_reasons', 'service_subtypes', ['subtype_id'], ['subtype_id'], ondelete='SET NULL')
    op.drop_column('company_settings', 'max_appointment_reasons')
