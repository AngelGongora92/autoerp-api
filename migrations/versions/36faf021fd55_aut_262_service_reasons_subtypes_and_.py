"""aut_262_service_reasons_subtypes_and_order_items

Revision ID: 36faf021fd55
Revises: 3f20f1d8f1ac
Create Date: 2026-12-23 13:02:21.432598

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '36faf021fd55'
down_revision: Union[str, Sequence[str], None] = '3f20f1d8f1ac'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: service_subtypes, service_reasons multi-tenant, order_items extensions."""
    # 1. Crear tabla service_subtypes
    op.create_table(
        'service_subtypes',
        sa.Column('subtype_id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.company_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('subtype_id'),
        sa.UniqueConstraint('company_id', 'name', name='uq_service_subtypes_company_name'),
    )
    op.create_index(op.f('ix_service_subtypes_company_id'), 'service_subtypes', ['company_id'], unique=False)

    # 2. Renombrar appointment_reasons -> service_reasons
    op.rename_table('appointment_reasons', 'service_reasons')

    # Eliminar restricción UNIQUE global previa sobre 'reason' (cualquiera sea su nombre autogenerado)
    op.execute("""
        DO $$
        DECLARE
            con_name text;
        BEGIN
            FOR con_name IN
                SELECT c.conname
                FROM pg_constraint c
                JOIN pg_class t ON c.conrelid = t.oid
                JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(c.conkey)
                WHERE t.relname = 'service_reasons'
                  AND c.contype = 'u'
                  AND array_length(c.conkey, 1) = 1
                  AND a.attname = 'reason'
            LOOP
                EXECUTE format('ALTER TABLE service_reasons DROP CONSTRAINT %I', con_name);
            END LOOP;
        END $$;
    """)

    # 3. Agregar columnas multi-tenant y subtipo/activo a service_reasons
    op.add_column('service_reasons', sa.Column('company_id', sa.Integer(), nullable=True))
    op.add_column('service_reasons', sa.Column('subtype_id', sa.Integer(), nullable=True))
    op.add_column('service_reasons', sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False))

    # 4. Migrar motivos existentes a cada empresa activa sin pérdida de historial
    conn = op.get_bind()
    companies = conn.execute(sa.text("SELECT company_id FROM companies ORDER BY company_id")).fetchall()
    existing_reasons = conn.execute(
        sa.text("SELECT reason_id, reason, duration_minutes FROM service_reasons WHERE company_id IS NULL ORDER BY reason_id")
    ).fetchall()

    if companies and existing_reasons:
        conn.execute(sa.text(
            "SELECT setval(pg_get_serial_sequence('service_reasons', 'reason_id'), "
            "COALESCE((SELECT MAX(reason_id) FROM service_reasons), 1), true)"
        ))
        first_company_id = companies[0][0]
        mapping = {}  # (old_reason_id, company_id) -> new_reason_id

        for old_id, reason_text, duration in existing_reasons:
            for (comp_id,) in companies:
                res = conn.execute(
                    sa.text(
                        "INSERT INTO service_reasons (company_id, reason, duration_minutes, is_active) "
                        "VALUES (:cid, :reason, :dur, true) RETURNING reason_id"
                    ),
                    {"cid": comp_id, "reason": reason_text, "dur": duration or 60},
                )
                new_id = res.scalar()
                mapping[(old_id, comp_id)] = new_id

        # Re-apuntar appointment_items.reason_id según company_id de su cita
        appt_rows = conn.execute(
            sa.text(
                "SELECT ai.appointment_item_id, ai.reason_id, COALESCE(a.company_id, :fallback_cid) "
                "FROM appointment_items ai "
                "JOIN appointments a ON a.appointment_id = ai.appointment_id "
                "WHERE ai.reason_id IS NOT NULL"
            ),
            {"fallback_cid": first_company_id},
        ).fetchall()
        for item_id, old_reason_id, comp_id in appt_rows:
            new_id = mapping.get((old_reason_id, comp_id)) or mapping.get((old_reason_id, first_company_id))
            if new_id:
                conn.execute(
                    sa.text("UPDATE appointment_items SET reason_id = :nid WHERE appointment_item_id = :iid"),
                    {"nid": new_id, "iid": item_id},
                )

        # Re-apuntar order_items.reason_id según company_id de su orden
        order_rows = conn.execute(
            sa.text(
                "SELECT oi.order_item_id, oi.reason_id, COALESCE(o.company_id, :fallback_cid) "
                "FROM order_items oi "
                "JOIN orders o ON o.order_id = oi.order_id "
                "WHERE oi.reason_id IS NOT NULL"
            ),
            {"fallback_cid": first_company_id},
        ).fetchall()
        for item_id, old_reason_id, comp_id in order_rows:
            new_id = mapping.get((old_reason_id, comp_id)) or mapping.get((old_reason_id, first_company_id))
            if new_id:
                conn.execute(
                    sa.text("UPDATE order_items SET reason_id = :nid WHERE order_item_id = :iid"),
                    {"nid": new_id, "iid": item_id},
                )

        # Eliminar los registros globales originales sin company_id
        conn.execute(sa.text("DELETE FROM service_reasons WHERE company_id IS NULL"))

    # Aplicar NOT NULL, FKs, índice y unique constraint compuesto en service_reasons
    op.alter_column('service_reasons', 'company_id', existing_type=sa.Integer(), nullable=False)
    op.create_index(op.f('ix_service_reasons_company_id'), 'service_reasons', ['company_id'], unique=False)
    op.create_foreign_key(
        'fk_service_reasons_company_id', 'service_reasons', 'companies', ['company_id'], ['company_id'], ondelete='CASCADE'
    )
    op.create_foreign_key(
        'fk_service_reasons_subtype_id', 'service_reasons', 'service_subtypes', ['subtype_id'], ['subtype_id'], ondelete='SET NULL'
    )
    op.create_unique_constraint('uq_service_reasons_company_reason', 'service_reasons', ['company_id', 'reason'])

    # 5. Ampliar order_items (appointment_items permanece con sus columnas actuales)
    op.add_column('order_items', sa.Column('subtype_id', sa.Integer(), nullable=True))
    op.add_column('order_items', sa.Column('details', sa.Text(), nullable=True))
    op.add_column('order_items', sa.Column('customer_comments', sa.Text(), nullable=True))
    op.add_column('order_items', sa.Column('internal_observations', sa.Text(), nullable=True))
    op.create_foreign_key(
        'fk_order_items_subtype_id', 'order_items', 'service_subtypes', ['subtype_id'], ['subtype_id'], ondelete='SET NULL'
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('fk_order_items_subtype_id', 'order_items', type_='foreignkey')
    op.drop_column('order_items', 'internal_observations')
    op.drop_column('order_items', 'customer_comments')
    op.drop_column('order_items', 'details')
    op.drop_column('order_items', 'subtype_id')

    op.drop_constraint('uq_service_reasons_company_reason', 'service_reasons', type_='unique')
    op.drop_constraint('fk_service_reasons_subtype_id', 'service_reasons', type_='foreignkey')
    op.drop_constraint('fk_service_reasons_company_id', 'service_reasons', type_='foreignkey')
    op.drop_index(op.f('ix_service_reasons_company_id'), table_name='service_reasons')
    op.drop_column('service_reasons', 'is_active')
    op.drop_column('service_reasons', 'subtype_id')
    op.drop_column('service_reasons', 'company_id')

    op.rename_table('service_reasons', 'appointment_reasons')

    op.drop_index(op.f('ix_service_subtypes_company_id'), table_name='service_subtypes')
    op.drop_table('service_subtypes')
