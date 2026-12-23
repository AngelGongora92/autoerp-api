# Especificación Backend - AUT-262

## 1. Modelos SQLAlchemy (`BE/api/database.py`)
- **Nueva tabla `service_subtypes` (`ServiceSubtype`):**
  - `subtype_id` (`Integer`, PK)
  - `company_id` (`Integer`, `ForeignKey('companies.company_id', ondelete='CASCADE')`, `nullable=False`, `index=True`)
  - `name` (`String(100)`, `nullable=False`)
  - `is_active` (`Boolean`, `default=True`, `server_default='true'`, `nullable=False`)
  - `created_at` (`TIMESTAMP(timezone=True)`, `server_default=func.now()`, `nullable=False`)
  - `UniqueConstraint('company_id', 'name', name='uq_service_subtypes_company_name')`

- **Tabla `service_reasons` (`ServiceReason`, renombrada desde `appointment_reasons`):**
  - `reason_id` (`Integer`, PK)
  - `company_id` (`Integer`, `ForeignKey('companies.company_id', ondelete='CASCADE')`, `nullable=False`, `index=True`)
  - `subtype_id` (`Integer`, `ForeignKey('service_subtypes.subtype_id', ondelete='SET NULL')`, `nullable=True`)
  - `reason` (`String(128)`, `nullable=False`)
  - `duration_minutes` (`Integer`, `default=60`, `server_default='60'`, `nullable=False`)
  - `is_active` (`Boolean`, `default=True`, `server_default='true'`, `nullable=False`)
  - `UniqueConstraint('company_id', 'reason', name='uq_service_reasons_company_reason')`
  - *(Mantener alias `AppointmentReason = ServiceReason` solo si algún import interno heredado lo necesita durante la transición, apuntando todo a `ServiceReason` / `service_reasons`).*

- **Tabla `order_items` (`OrderItem`):**
  - Conservar `order_item_id`, `order_id`, `reason_id` (`FK -> service_reasons.reason_id`), `custom_description`, `notes`, `priority_id`, `quantity`, `unit_price`, `is_approved`, `created_at`.
  - Agregar (todos `nullable=True`):
    - `subtype_id` (`Integer`, `ForeignKey('service_subtypes.subtype_id', ondelete='SET NULL')`, `nullable=True`)
    - `details` (`Text`, `nullable=True`)
    - `customer_comments` (`Text`, `nullable=True`)
    - `internal_observations` (`Text`, `nullable=True`)
  - Relaciones: `subtype = relationship('ServiceSubtype')`, `reason = relationship('ServiceReason')`, `priority = relationship('Priority')`.

- **Tabla `appointment_items` (`AppointmentItem`):**
  - Mantener columnas actuales; actualizar FK `reason_id` -> `service_reasons.reason_id`.

## 2. Migración Alembic
1. Crear tabla `service_subtypes`.
2. Renombrar `appointment_reasons` -> `service_reasons` y eliminar restricción `UNIQUE` global sobre `reason`.
3. Agregar `company_id` (`nullable=True` temporalmente), `subtype_id` (`nullable=True`) e `is_active` (`server_default='true'`).
4. Copiar los registros existentes de `service_reasons` por cada empresa en `companies`, re-apuntar `appointment_items.reason_id` y `order_items.reason_id` al `reason_id` de la empresa correspondiente de su cita/orden, eliminar los registros huérfanos originales sin `company_id`, y aplicar `ALTER COLUMN company_id SET NOT NULL` + `UniqueConstraint('company_id', 'reason')`.
5. Agregar `subtype_id`, `details`, `customer_comments`, `internal_observations` (`nullable=True`) a `order_items`.

## 3. Endpoints y Schemas
- **Catálogo por Tenant (`BE/api/service_catalog.py` o en `BE/api/settings.py` / router dedicado):**
  - `GET /service-reasons/`: Lista motivos del tenant (`current_user.company_id`), con `subtype` anidado.
  - `POST /service-reasons/`: Crea motivo para el tenant (`subtype_id` opcional; `null` o vacío permitido).
  - `PUT /service-reasons/{reason_id}` / `DELETE /service-reasons/{reason_id}`: Edita o elimina motivo verificando `company_id`.
  - `GET /service-subtypes/`, `POST /service-subtypes/`, `PUT /service-subtypes/{subtype_id}`, `DELETE /service-subtypes/{subtype_id}`: CRUD por `current_user.company_id`.
- **Consumidores existentes:**
  - `GET /appointments/reasons`: Filtrar `ServiceReason` por `company_id == current_user.company_id` y `is_active == True`.
  - `GET /appointments/public/config`: Filtrar `ServiceReason` por `company_id` y `is_active == True`.
  - `POST /orders/`: Al crear orden desde `appointment_id`, copiar `reason_id`, `subtype_id` (desde `item.reason.subtype_id` si existe) y `notes` -> `customer_comments` y `notes` en `OrderItem`.
  - `GET /orders/{order_id}` (`OrderResponseNested`): Incluir `items` con `reason`, `subtype`, `priority`, `details`, `customer_comments`, `internal_observations`.

## 4. Onboarding (`TENANT_ONBOARDING.md`)
- Actualizar `TENANT_ONBOARDING.md` documentando la creación inicial de `service_reasons` (y opcionalmente `service_subtypes`) al dar de alta un nuevo tenant.
