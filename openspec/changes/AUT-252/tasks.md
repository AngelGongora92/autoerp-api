# Tareas Backend - AUT-252

- [x] **Modificar Endpoint `GET /customers/search`**:
  - [x] Agregar el parámetro opcional `email: Optional[str] = None` en el router `BE/api/customers.py`.
  - [x] Actualizar la consulta de SQLAlchemy para filtrar por `Customer.email` cuando se proporcione el parámetro.
- [x] **Verificar y Ajustar Endpoint `POST /orders/`**:
  - [x] Revisar el handler de creación de orden en `BE/api/orders.py`.
  - [x] Asegurar que al recibir `appointment_id`, se actualicen los campos `customer_id`, `vehicle_id`, `order_id` y `status_id = 4` en la cita correspondiente dentro de la misma transacción.
- [x] **Pruebas y Validación**:
  - [x] Escribir test unitario/integración para la búsqueda de clientes por email.
  - [x] Escribir test unitario/integración para verificar la actualización del estado y vinculación de la cita al crear una orden.
