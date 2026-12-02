# Propuesta Backend para AUT-254

### Contexto y Problemática
Actualmente, el endpoint `GET /orders/{order_id}` utiliza el esquema Pydantic `OrderResponse`, el cual solo expone IDs planos (`customer_id`, `vehicle_id`, etc.). Esto provoca que el Frontend muestre tarjetas vacías o con valores por defecto ("Sin Cliente", "Sin Vehículo") al acceder al detalle de una orden.

### Solución Propuesta
1. Cambiar el `response_model` del endpoint `GET /orders/{order_id}` en `BE/api/orders.py` a `OrderResponseNested`.
2. Incorporar `joinedload` / `selectinload` en la consulta SQLAlchemy del servicio/endpoint para precargar de forma eficiente las relaciones anidadas (`customer`, `vehicle`, `advisor`, `mechanic`, `items.reason`).
3. Garantizar que no existan inconsistencias ni problemas N+1 de consulta a la base de datos.
