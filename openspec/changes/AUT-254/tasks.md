# Tareas Backend para AUT-254

- [x] Actualizar el handler de `GET /orders/{order_id}` en `BE/api/orders.py` para usar `response_model=OrderResponseNested`.
- [x] Agregar opciones `joinedload` / `selectinload` a la consulta SQLAlchemy para cargar relaciones anidadas.
- [x] Crear/Actualizar pruebas automatizadas en `tests/test_orders.py` validando la estructura y datos anidados de `GET /orders/{order_id}`.
- [x] Ejecutar la suite de pruebas (`pytest`) y verificar respuesta adecuada.
