# Propuesta Backend para AUT-269

## Resumen
Habilitar la recepción y persistencia de `order_items` directamente desde `POST /orders/` (`CreateOrder`) — tanto para órdenes creadas sin cita como para órdenes con cita cuyos motivos fueron editados o ampliados en `NewOrderPage` — y agregar `PUT /orders/{order_id}/items` para sincronizar los ítems de una orden borrador si el usuario regresa desde Inventarios al bloque de Motivos sin duplicar la orden.

## Impacto
- **APIs (`BE/api/orders.py`, `BE/api/schemas/user.py`):**
  - Nuevo schema `OrderItemCreate` (`reason_id`, `subtype_id`, `customer_comments`, `internal_observations`, `priority_id`).
  - `CreateOrder` acepta `items: Optional[List[OrderItemCreate]] = None`.
  - Nuevo endpoint `PUT /orders/{order_id}/items` para reemplazar/sincronizar los `order_items` de la orden en el tenant.
- **Base de datos:** Sin cambios de esquema (la tabla `order_items` ya cuenta con todas las columnas requeridas).
