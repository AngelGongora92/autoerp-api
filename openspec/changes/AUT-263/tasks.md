# Tareas Backend - AUT-263

- [x] **1. Modelos y Migración Alembic (`BE/api/database.py`, `BE/migrations/versions/`)**
  - [x] Agregar `require_subtype` en `ServiceReason`, `has_questionnaire` en `ServiceSubtype`, crear modelo `ServiceSubtypeQuestion` y agregar `questionnaire_answers` (`JSONB`) en `OrderItem`.
  - [x] Generar y validar migración con `alembic revision --autogenerate`, revisar `upgrade()`/`downgrade()`, ejecutar `alembic heads` y `alembic upgrade head`.
- [x] **2. Catálogo de Preguntas (`BE/api/service_catalog.py`, `BE/api/schemas/user.py`)**
  - [x] Actualizar schemas de `ServiceReason`, `ServiceSubtype` y agregar `ServiceSubtypeQuestion*` + `OrderItemQuestionAnswer`.
  - [x] Implementar `GET /service-subtypes/{subtype_id}/questions` y `PUT /service-subtypes/{subtype_id}/questions` con soporte de orden y tipos (`checkbox`, `text`, `textarea`, `numeric`, `slider`).
- [x] **3. Validación y Persistencia en Órdenes (`BE/api/orders.py`)**
  - [x] Validar `require_subtype`, preguntas `is_mandatory` y persistir `questionnaire_answers` en `POST /orders/` y `PUT /orders/{order_id}/items`.
- [x] **4. Pruebas (`BE/tests/test_aut_263.py`)**
  - [x] Probar CRUD/reorden de preguntas por subtipo, validación de `require_subtype`, validación de preguntas obligatorias y persistencia del snapshot en `order_items`.
