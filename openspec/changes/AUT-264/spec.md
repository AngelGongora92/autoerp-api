# Especificación Backend para AUT-264

## Requerimientos Funcionales

### 1. Jerarquía 1:N `service_reasons` → `service_subtypes`
1. **Modelos (`BE/api/database.py`):**
   - `ServiceSubtype`: agregar `reason_id = Column(Integer, ForeignKey("service_reasons.reason_id", ondelete="CASCADE"), nullable=False, index=True)`. Definir unicidad `(reason_id, name)`. Mantener `company_id`, `name`, `is_active`, `created_at`.
   - `ServiceReason`: eliminar columna y relación `subtype_id`; agregar relación `subtypes = relationship("ServiceSubtype", back_populates="reason", cascade="all, delete-orphan")`.
2. **Migración Alembic (`BE/alembic/versions/`):**
   - Manejar de forma segura cualquier fila existente en `service_subtypes` si existiera (ej. eliminar o limpiar huérfanos sin motivo asignable en caso de que hubiera registros previos sin uso, ya que un subtipo sin motivo no es válido).
   - Agregar `reason_id` `NOT NULL` con FK `ON DELETE CASCADE` y constraint única `(reason_id, name)`.
   - Eliminar `subtype_id` (y su FK/índice) de `service_reasons`.
   - Garantizar `upgrade()` y `downgrade()` consistentes y una única cabeza en `alembic heads`.
3. **Endpoints y Schemas (`BE/api/service_catalog.py`, `BE/api/schemas/user.py`):**
   - `POST /service-subtypes/`: requerir `reason_id`, validar que el motivo pertenezca a `current_user.company_id`, y validar unicidad del nombre dentro de ese `reason_id`.
   - `GET /service-subtypes/`: aceptar filtro opcional `reason_id` para listar subtipos de un motivo específico.
   - `GET /service-reasons/`: incluir `subtypes` anidados en la respuesta (filtrados por activos según corresponda) para facilitar la vista en `Configuración → Servicio`.
   - `PUT /service-subtypes/{subtype_id}` / `DELETE /service-subtypes/{subtype_id}`: respetar `company_id` y la pertenencia al motivo padre.

### 2. Límite configurable `max_appointment_reasons`
1. **Modelo (`CompanySettings` en `BE/api/database.py`):**
   - Agregar `max_appointment_reasons = Column(Integer, default=6, server_default="6", nullable=False)`.
   - Incluir en la misma migración Alembic de `AUT-264`.
2. **Configuración (`BE/api/settings.py` o `BE/api/appointments.py` / schemas):**
   - Exponer `max_appointment_reasons` en `GET` y `PUT` de `/settings/appointment-config` (validando rango razonable, ej. `>= 1` y `<= 50`).
   - Exponer `max_appointment_reasons` en `GET /appointments/public/config/{company_id}`.

### 3. Múltiples motivos (incluyendo repetidos) y suma de duración en Citas
1. **Citas Internas (`POST /appointments/` en `BE/api/appointments.py`):**
   - Validar que la cantidad total de ítems (`items` o `reason_ids`) sea `<= settings.max_appointment_reasons` (retornar `HTTP 400` si excede).
   - Permitir múltiples `items` con el mismo `reason_id` y distintas `notes`.
   - Calcular `duration_minutes` sumando la duración de cada ítem agregado si no se envía duración explícita.
2. **Portal Público (`POST /appointments/public/{company_id}` en `BE/api/appointments.py`):**
   - Actualizar schema `PublicAppointmentCreate` para aceptar `items: Optional[List[AppointmentItemCreate]]` (con `reason_id` y `notes`), manteniendo compatibilidad hacia atrás con `reason_ids`.
   - Validar que la cantidad de ítems sea `>= 1` y `<= settings.max_appointment_reasons`.
   - Permitir repetir el mismo `reason_id` con distintos detalles (`notes`).
   - Calcular `duration_minutes` sumando `reason.duration_minutes` **por cada ítem agregado** (si un motivo se agrega 2 veces, su duración se suma 2 veces).
