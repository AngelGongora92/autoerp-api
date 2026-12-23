# Tareas Backend - AUT-264

- [x] **1. Modelos y Migración Alembic (`BE/api/database.py`, `BE/alembic/versions/`)**
  - [x] Actualizar `ServiceSubtype` con `reason_id` (`NOT NULL`, FK → `service_reasons.reason_id`, `ON DELETE CASCADE`) y `UniqueConstraint('reason_id', 'name')`.
  - [x] Eliminar `subtype_id` de `ServiceReason` y añadir relación `subtypes`.
  - [x] Agregar `max_appointment_reasons = Column(Integer, default=6, server_default="6", nullable=False)` en `CompanySettings`.
  - [x] Generar y validar migración con `alembic revision --autogenerate -m "AUT-264 service_subtypes_reason_fk_and_max_appointment_reasons"`, revisar `upgrade()`/`downgrade()`, ejecutar `alembic heads` y `alembic upgrade head`.
- [x] **2. Catálogo de Motivos y Subtipos (`BE/api/service_catalog.py`, `BE/api/schemas/user.py`)**
  - [x] Actualizar schemas de `ServiceReason` (incluir `subtypes`, quitar `subtype_id`) y `ServiceSubtype` (requerir `reason_id`).
  - [x] Actualizar endpoints de `/service-reasons` y `/service-subtypes` validando `reason_id` del tenant.
- [x] **3. Configuración y Endpoints de Citas (`BE/api/appointments.py`, `BE/api/settings.py`)**
  - [x] Exponer y actualizar `max_appointment_reasons` en `/settings/appointment-config` y `/appointments/public/config/{company_id}`.
  - [x] Validar `max_appointment_reasons` en `POST /appointments/` y `POST /appointments/public/{company_id}`.
  - [x] Soportar `items` con `notes` y motivos repetidos en `POST /appointments/public/{company_id}`, sumando `duration_minutes` por cada ítem agregado.
- [x] **4. Pruebas (`BE/tests/`)**
  - [x] Agregar/actualizar tests cubriendo 1:N motivo→subtipo, límite `max_appointment_reasons`, motivos repetidos y suma de duración en cita interna y pública.
  - [x] Ejecutar `tests/test_aut_264.py` y confirmar que todas las pruebas pasan sin errores.
