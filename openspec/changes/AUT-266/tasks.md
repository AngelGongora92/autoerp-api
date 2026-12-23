# Tareas Backend - AUT-266

- [ ] **1. Sanitización y validación en Clientes (`BE/api/customers.py`)**
  - [ ] Inspeccionar columnas `fname`, `lname`, `cname`, `is_company` en `BE/api/database.py` y endpoints en `BE/api/customers.py`.
  - [ ] Aplicar regla estricta según `is_company` en `POST /customers/` y `PUT /customers/{customer_id}` (`is_company=False` → `cname=None`; `is_company=True` → solo `cname`, limpiando `fname`/`lname`).
- [ ] **2. Migración Alembic de limpieza (`BE/migrations/versions/`)**
  - [ ] Crear migración para limpiar `cname = NULL` donde `is_company = FALSE AND cname IS NOT NULL`.
  - [ ] Verificar `alembic heads` único y ejecutar `alembic upgrade head`.
- [ ] **3. Pruebas (`BE/tests/test_aut_266.py`)**
  - [ ] Verificar creación y actualización con `is_company=False` (limpia `cname`) y `is_company=True` (limpia `fname`/`lname` y exige `cname`).
