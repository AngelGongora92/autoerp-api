# Especificación Backend - AUT-252

## 1. Modificación de Endpoint `GET /customers/search`

- **Ruta:** `GET /customers/search`
- **Parámetros de consulta (Query Params):**
  - `query` (Optional[str]): Búsqueda general por nombre/apellido.
  - `phone` (Optional[str]): Búsqueda por número telefónico.
  - `email` (Optional[str]): **(NUEVO)** Búsqueda opcional por correo electrónico del cliente.
- **Lógica SQLAlchemy:**
  - Incluir condición `Customer.email.ilike(f"%{email}%")` o coincidencia exacta/parcial cuando el parámetro esté presente.
- **Respuesta (200 OK):** `List[CustomerSchema]`

## 2. Verificación/Ajuste en `POST /orders/`

- **Ruta:** `POST /orders/`
- **Payload de Entrada (Body):** Incluye `appointment_id`, `customer_id`, `vehicle_id`, etc.
- **Lógica de Negocio:**
  1. Crear la Orden de Servicio (`Order`).
  2. Si `appointment_id` viene en el payload:
     - Obtener la cita `appointment = db.query(Appointment).get(appointment_id)`.
     - Asignar `appointment.customer_id = payload.customer_id`.
     - Asignar `appointment.vehicle_id = payload.vehicle_id`.
     - Asignar `appointment.order_id = new_order.id`.
     - Asignar `appointment.status_id = 4` (Atendida).
  3. Commit de la transacción.
