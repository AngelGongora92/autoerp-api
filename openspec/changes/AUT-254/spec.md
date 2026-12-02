# Especificación Técnica Backend para AUT-254

### Endpoint Modificado
`GET /orders/{order_id}`

* **Response Model:** `OrderResponseNested`
* **Estrategia ORM:**
  ```python
  query = db.query(Order).options(
      joinedload(Order.customer),
      joinedload(Order.vehicle).joinedload(Vehicle.model).joinedload(Model.make),
      joinedload(Order.vehicle).joinedload(Vehicle.motor),
      joinedload(Order.advisor),
      joinedload(Order.mechanic),
      selectinload(Order.items).joinedload(OrderItem.reason)
  ).filter(Order.order_id == order_id)
  ```

### Cambios en Base de Datos / Alembic
* N/A (No requiere cambios de esquema ni migraciones).
