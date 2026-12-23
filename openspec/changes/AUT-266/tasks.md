# Tareas Backend - AUT-266

- [x] **1. Sanitización y validación en Clientes (`BE/api/customers.py`)**
  - [x] Inspeccionar columnas `fname`, `lname`, `cname`, `is_company` en `BE/api/database.py` y endpoints en `BE/api/customers.py`.
  - [x] Aplicar regla estricta según `is_company` en `POST /customers/` y `PUT /customers/{customer_id}` (`is_company=False` → `cname=None`; `is_company=True` → solo `cname`, limpiando `fname`/`lname`).
- [x] **2. Migración Alembic de limpieza (`BE/migrations/versions/`)**
  - [x] Crear migración para limpiar `cname = NULL` donde `is_company = FALSE AND cname IS NOT NULL`.
  - [x] Verificar `alembic heads` único y ejecutar `alembic upgrade head`.
- [x] **3. Pruebas (`BE/tests/test_aut_266.py`)**
  - [x] Verificar creación y actualización con `is_company=False` (limpia `cname`) y `is_company=True` (limpia `fname`/`lname` y exige `cname`).
