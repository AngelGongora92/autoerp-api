# Especificación Backend para AUT-269

## Requerimientos Funcionales

### 1. Schema `OrderItemCreate` y `CreateOrder` (`BE/api/schemas/user.py`)
- **`OrderItemCreate`:**
  - `reason_id: int` (obligatorio)
  - `subtype_id: Optional[int] = None`
  - `customer_comments: Optional[str] = None`
  - `internal_observations: Optional[str] = None`
  - `priority_id: Optional[int] = None`
- **`CreateOrder`:**
  - Agregar `items: Optional[List[OrderItemCreate]] = None`.

### 2. Creación de Ítems en `POST /orders/` (`BE/api/orders.py`)
- Extraer `items_input = order_dict.pop("items", None)` antes de instanciar `Order(**order_dict)`.
- Validar cada `reason_id` (pertenece a `current_user.company_id` y existe) y `subtype_id` opcional (si se envía, pertenece al `reason_id` seleccionado y a `current_user.company_id`).
- Si `items_input` viene presente (con o sin `appointment_id`), crear los `OrderItem` a partir de `items_input`, usando `priority_id` del ítem (o `new_order.priority_id or 2` por defecto), `quantity=1.0`, `unit_price=0.0`, `is_approved=False`.
- Si `items_input` es `None` y existe `appointment` con `appointment.items`, mantener el comportamiento actual de copiar `appointment.items`.

### 3. Sincronización de Ítems en `PUT /orders/{order_id}/items` (`BE/api/orders.py`)
- Recibir `List[OrderItemCreate]` (requiere al menos 1 ítem o lista válida).
- Verificar que la orden pertenezca a `current_user.company_id`.
- Validar todos los `reason_id` y `subtype_id` contra `current_user.company_id`.
- Reemplazar los `OrderItem` existentes de esa orden por la nueva lista y retornar la orden o lista actualizada de ítems (`List[OrderItemResponse]`).
