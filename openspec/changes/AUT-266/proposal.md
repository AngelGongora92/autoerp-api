# Propuesta Backend para AUT-266

## Resumen
Blindar la creación y actualización de clientes (`POST /customers/` y `PUT /customers/{customer_id}`) para que `cname`, `fname` y `lname` sean coherentes con `is_company`, y ejecutar una migración Alembic de limpieza de datos para eliminar cualquier `cname` residual en clientes registrados con `is_company = False`.

## Impacto
- **Base de datos / Alembic:** Migración de datos segura que limpia `customers.cname = NULL` donde `is_company = FALSE AND cname IS NOT NULL` (sin pérdida de datos de persona).
- **APIs (`BE/api/customers.py`):** Sanitización y validación en `POST /customers/` y `PUT /customers/{customer_id}`: cuando `is_company == False`, forzar `cname = None` y requerir `fname`/`lname`; cuando `is_company == True`, forzar `fname = None`/`lname = None` (o vacío si `NOT NULL`) y requerir `cname`.
