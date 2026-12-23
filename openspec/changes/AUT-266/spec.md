# Especificación Backend para AUT-266

## Requerimientos Funcionales

### 1. Sanitización y Validación en Endpoints de Clientes (`BE/api/customers.py`)
1. **`POST /customers/` (y endpoints equivalentes de creación de cliente):**
   - Si `is_company == False`:
     - Forzar `cname = None`.
     - Validar que `fname` y `lname` no estén vacíos (`HTTP 400` si faltan).
   - Si `is_company == True`:
     - Validar que `cname` no esté vacío (`HTTP 400` si falta).
     - Limpiar `fname` y `lname` (`None` si son `nullable=True` en BD, o `""` si son `NOT NULL`).
2. **`PUT /customers/{customer_id}`:**
   - Evaluar el valor resultante de `is_company` (el enviado o el actual del registro).
   - Aplicar las mismas reglas: si resulta `False`, limpiar `cname = None`; si resulta `True`, limpiar `fname`/`lname` y exigir `cname` no vacío.

### 2. Migración Alembic de Limpieza de Datos (`BE/migrations/versions/`)
- Crear migración (`alembic revision -m "AUT-266 cleanup residual cname on non company customers"`) que ejecute:
  - `UPDATE customers SET cname = NULL WHERE is_company = FALSE AND cname IS NOT NULL;`
- Mantener `downgrade()` no destructivo (no-op documentado, ya que son datos residuales inválidos).
- Verificar una única cabeza en `alembic heads` y ejecución limpia de `alembic upgrade head`.
