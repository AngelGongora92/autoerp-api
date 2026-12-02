# Tareas Backend - AUT-252

- [ ] **Modificar Endpoint `GET /customers/search`**:
  - [ ] Agregar el parámetro opcional `email: Optional[str] = None` en el router `BE/api/customers.py`.
  - [ ] Actualizar la consulta de SQLAlchemy para filtrar por `Customer.email` cuando se proporcione el parámetro.
- [ ] **Verificar y Ajustar Endpoint `POST /orders/`**:
  - [ ] Revisar el handler de creación de orden en `BE/api/orders.py`.
  - [ ] Asegurar que al recibir `appointment_id`, se actualicen los campos `customer_id`, `vehicle_id`, `order_id` y `status_id = 4` en la cita correspondiente dentro de la misma transacción.
- [ ] **Pruebas y Validación**:
  - [ ] Escribir test unitario/integración para la búsqueda de clientes por email.
  - [ ] Escribir test unitario/integración para verificar la actualización del estado y vinculación de la cita al crear una orden.
