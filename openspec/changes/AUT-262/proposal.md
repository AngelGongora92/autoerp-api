# Propuesta Backend para AUT-262

## Resumen
Evolucionar el catálogo global `appointment_reasons` a **`service_reasons`** multi-tenant (`company_id`), introducir subtipos configurables por taller (**`service_subtypes`**), ampliar **`order_items`** con campos detallados (`subtype_id`, `details`, `customer_comments`, `internal_observations`), mantener `appointment_items` con su estructura actual, actualizar `TENANT_ONBOARDING.md` y migrar todos los endpoints consumidores sin pérdida de datos históricos.

## Impacto
- **Base de datos / Alembic:** Migración segura que crea `service_subtypes`, renombra `appointment_reasons` a `service_reasons`, agrega `company_id`/`subtype_id`/`is_active`, copia motivos actuales a cada empresa activa y re-apunta las FKs existentes en `appointment_items` y `order_items`, además de agregar las columnas opcionales a `order_items`.
- **APIs:** Nuevos endpoints `/service-reasons` y `/service-subtypes` por tenant; actualización de `/appointments/reasons`, `/appointments/public/config`, `/settings/...` y `POST /orders/`.
