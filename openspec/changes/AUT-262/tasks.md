# Tareas Backend - AUT-262

- [ ] **1. Modelos SQLAlchemy (`BE/api/database.py`):**
  - Crear modelo `ServiceSubtype` (`service_subtypes`).
  - Renombrar/actualizar `AppointmentReason` -> `ServiceReason` (`service_reasons`) con `company_id`, `subtype_id` nullable, `is_active` y `UniqueConstraint('company_id', 'reason')`.
  - Ampliar `OrderItem` con `subtype_id`, `details`, `customer_comments`, `internal_observations` (todos `nullable=True`) y actualizar FKs en `AppointmentItem` y `OrderItem`.
- [ ] **2. Migración Alembic:**
  - Generar y validar migración que crea `service_subtypes`, renombra `appointment_reasons` -> `service_reasons`, puebla por cada empresa existente re-apuntando `appointment_items`/`order_items`, y agrega columnas a `order_items`.
  - Verificar `alembic heads` y `alembic upgrade head`.
- [ ] **3. Schemas y Endpoints Multi-tenant:**
  - Actualizar schemas en `BE/api/schemas/appointments.py`, `BE/api/schemas/settings.py` y `BE/api/schemas/user.py`.
  - Implementar CRUD por tenant para `/service-reasons` y `/service-subtypes`.
  - Actualizar `/appointments/reasons`, `/appointments/public/config`, `/settings/...` y `POST /orders/` + `GET /orders/{order_id}`.
- [ ] **4. Onboarding y Pruebas:**
  - Actualizar `TENANT_ONBOARDING.md` con la siembra inicial de `service_reasons`.
  - Crear y ejecutar `tests/test_aut_262.py` validando aislamiento multi-tenant, subtipo opcional vacío/null, conversión cita → orden y serialización de `order_items`.
