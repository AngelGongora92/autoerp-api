# Propuesta Backend para AUT-264

## Resumen
Ajustar la relación del catálogo de servicio para que **`service_subtypes`** dependa estrictamente en relación **1:N** de **`service_reasons`** (un subtipo no puede existir sin motivo padre), agregar el parámetro **`max_appointment_reasons`** (default `6`) a **`CompanySettings`**, y actualizar los endpoints internos y públicos de citas para soportar la adición múltiple del mismo motivo con distintos detalles y sumar su duración por cada fila agregada.

## Impacto
- **Base de datos / Alembic:** Migración segura que agrega `reason_id` (`NOT NULL`, FK → `service_reasons.reason_id`, `ON DELETE CASCADE`) e índice/unique `(reason_id, name)` en `service_subtypes`, elimina `subtype_id` de `service_reasons`, y agrega `max_appointment_reasons` (`Integer`, default `6`, `server_default='6'`, `nullable=False`) a `company_settings`.
- **APIs:** Actualización de `/service-reasons`, `/service-subtypes` (`BE/api/service_catalog.py`), `/settings/appointment-config`, `POST /appointments/` y `GET /appointments/public/config` + `POST /appointments/public/` (`BE/api/appointments.py`).
