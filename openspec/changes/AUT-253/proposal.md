# Propuesta Backend para AUT-253

## Análisis de Impacto
Tras revisar los requerimientos de la tarea **AUT-253**, se concluye que el trabajo es **100% Frontend**. Las API actuales de la plataforma AutoERP ya proporcionan toda la información necesaria para alimentar la nueva vista dedicada `/orders/:orderId`.

### Garantías del Backend Existente
1. **Cabecera y Tarjetas Resumen (Cliente, Vehículo, Operativo):**
   - `GET /orders/{order_id}` retorna el objeto completo de la orden incluyendo relaciones embebidas de `customer`, `vehicle`, `assigned_mechanic`, `assigned_advisor`, `appointment_id`, `cMileage`, `fuelLevel`, `serviceBay` y `orderDate`.
2. **Pestaña de Servicios:**
   - `GET /orders/{order_id}` ya incluye el arreglo `items` con sus relaciones de `reason` / servicio original.
3. **Pestañas Dinámicas de Inventario / Checklist:**
   - El catálogo de tipos de inventario por tenant se sirve vía `GET /orders/inventory-types/` y las respuestas registradas vía `GET /orders/{order_id}/inventory`.
4. **Guardado Independiente:**
   - Los endpoints de actualización parcial (`PATCH /orders/{order_id}`) y mutación de sub-recursos se mantienen intactos.
