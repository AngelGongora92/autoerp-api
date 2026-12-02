# Propuesta Backend para AUT-252

## Resumen del Cambio
Para habilitar el flujo de formalización de clientes/vehículos desde citas web confirmadas y la posterior generación de órdenes de servicio, el backend requiere:
1. **Búsqueda extendida de clientes**: Permitir la búsqueda por correo electrónico (`email`) en `GET /customers/search` para identificar duplicados durante el cotejo inline.
2. **Sincronización al crear Orden de Servicio**: Asegurar que al procesar `POST /orders/` incluyendo un `appointment_id`, la transacción actualice en la entidad `Appointment` los campos `customer_id`, `vehicle_id`, `order_id` y su estado a 'Atendida' (`status_id = 4`).

## Impacto en Base de Datos
- Sin cambios de esquema (no se requieren migraciones Alembic).
- Operaciones DML/Actualizaciones en la tabla `appointments` al generar una orden.
