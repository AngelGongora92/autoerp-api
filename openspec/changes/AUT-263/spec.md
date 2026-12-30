# Especificación Backend para AUT-263

## Requerimientos Funcionales

### 1. Modelos y Migración Alembic (`BE/api/database.py`, `BE/migrations/versions/`)
1. **`ServiceReason` (`service_reasons`):**
   - Agregar `require_subtype = Column(Boolean, default=False, server_default='false', nullable=False)`.
2. **`ServiceSubtype` (`service_subtypes`):**
   - Agregar `has_questionnaire = Column(Boolean, default=False, server_default='false', nullable=False)`.
   - Relación `questions = relationship('ServiceSubtypeQuestion', back_populates='subtype', cascade='all, delete-orphan', order_by='ServiceSubtypeQuestion.position')`.
3. **Nueva tabla `service_subtype_questions` (`ServiceSubtypeQuestion`):**
   - `question_id` (PK)
   - `subtype_id` (`Integer`, FK → `service_subtypes.subtype_id`, `ON DELETE CASCADE`, `nullable=False`, indexado)
   - `company_id` (`Integer`, FK → `companies.company_id`, `ON DELETE CASCADE`, `nullable=False`, indexado)
   - `label` (`String(255)`, `nullable=False`)
   - `input_type` (`String(50)`, `nullable=False`: `checkbox`, `text`, `textarea`, `numeric`, `slider`)
   - `position` (`Integer`, `nullable=False`, `default=0`)
   - `description` (`Text`, `nullable=True`)
   - `picture_upload` (`Boolean`, `nullable=False`, `default=False`, `server_default='false'`)
   - `is_mandatory` (`Boolean`, `nullable=False`, `default=False`, `server_default='false'`)
   - `is_active` (`Boolean`, `nullable=False`, `default=True`, `server_default='true'`)
4. **`OrderItem` (`order_items`):**
   - Agregar `questionnaire_answers = Column(JSONB, nullable=True)`.

### 2. Endpoints de Catálogo (`BE/api/service_catalog.py`, `BE/api/schemas/user.py`)
- `ServiceReasonResponse` / `ServiceReasonCreate` / `ServiceReasonUpdate`: incluir `require_subtype`.
- `ServiceSubtypeResponse` / `ServiceSubtypeCreate` / `ServiceSubtypeUpdate`: incluir `has_questionnaire` y `questions: List[ServiceSubtypeQuestionResponse] = []`.
- `GET /service-subtypes/{subtype_id}/questions`: retorna preguntas activas ordenadas por `position` del subtipo (validando `company_id`).
- `PUT /service-subtypes/{subtype_id}/questions`: sincroniza la lista ordenada de preguntas (crea nuevas, actualiza existentes por `question_id`, desactiva/elimina las removidas), validando `input_type` válido (`checkbox`, `text`, `textarea`, `numeric`, `slider`) y pertenencia al taller.

### 3. Validación y Persistencia en Órdenes (`BE/api/orders.py`)
- `OrderItemCreate` y `OrderItemResponse`: agregar `questionnaire_answers: Optional[List[OrderItemQuestionAnswer]] = None` (donde cada entrada contiene `question_id`, `label`, `input_type`, `answer`).
- En `_build_validated_order_items` (`POST /orders/` y `PUT /orders/{order_id}/items`):
  - Si el motivo tiene `require_subtype == True` y `subtype_id is None`, retornar `HTTP 400`.
  - Si el subtipo tiene `has_questionnaire == True`, validar que todas las preguntas activas con `is_mandatory == True` cuenten con respuesta no vacía en `questionnaire_answers`; de lo contrario retornar `HTTP 400`.
  - Guardar `questionnaire_answers` en `order_items.questionnaire_answers`.
