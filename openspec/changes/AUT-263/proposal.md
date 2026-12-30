# Propuesta Backend para AUT-263

## Resumen
Agregar soporte de **cuestionarios configurables por subtipo de servicio** (`service_subtype_questions`), el flag opcional **`require_subtype`** por motivo (`service_reasons`) para exigir subtipo en recepción de órdenes, el flag **`has_questionnaire`** por subtipo (`service_subtypes`), y la columna JSONB **`questionnaire_answers`** en `order_items` para almacenar el snapshot histórico de preguntas y respuestas en recepción.

## Impacto
- **Base de datos / Alembic:** Migración que agrega `service_reasons.require_subtype`, `service_subtypes.has_questionnaire`, crea la tabla `service_subtype_questions` y agrega `order_items.questionnaire_answers` (`JSONB`).
- **APIs (`BE/api/service_catalog.py`, `BE/api/orders.py`, `BE/api/schemas/user.py`):**
  - Endpoints `GET /service-subtypes/{subtype_id}/questions` y `PUT /service-subtypes/{subtype_id}/questions`.
  - Exposición de `require_subtype`, `has_questionnaire` y `questions` en `/service-reasons` y `/service-subtypes`.
  - Validación de `require_subtype`, preguntas `is_mandatory` y guardado de `questionnaire_answers` en `POST /orders/` y `PUT /orders/{order_id}/items`.
