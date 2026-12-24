# Tareas Backend - AUT-269

- [x] **1. Schemas (`BE/api/schemas/user.py`)**
  - [x] Agregar `OrderItemCreate` y campo `items: Optional[List[OrderItemCreate]] = None` en `CreateOrder`.
- [x] **2. Endpoints de Órdenes (`BE/api/orders.py`)**
  - [x] Crear helper de validación/construcción de `OrderItem` verificando pertenencia de `reason_id` y `subtype_id` al `company_id` del usuario.
  - [x] Actualizar `POST /orders/` para persistir `items` si vienen en el payload (manteniendo fallback de `appointment.items` cuando `items` es `None`).
  - [x] Implementar `PUT /orders/{order_id}/items` para sincronizar ítems de una orden existente.
- [x] **3. Pruebas (`BE/tests/test_aut_269.py`)**
  - [x] Probar creación de orden sin cita con `items`, creación con cita y `items` editados, y actualización vía `PUT /orders/{order_id}/items`.
