import asyncio
from datetime import datetime, timezone
from fastapi import HTTPException

from api.database import (
    SessionLocal,
    Customer,
    Order,
    OrderItem,
    ServiceReason,
    ServiceSubtype,
    User,
    Vehicle,
)
from api.orders import create_order, sync_order_items
from api.service_catalog import create_service_reason, create_service_subtype
from api.schemas.user import CreateOrder, OrderItemCreate, ServiceReasonCreate, ServiceSubtypeCreate


async def run_tests():
    db = SessionLocal()
    created_order_ids = []
    created_reason_ids = []
    try:
        user = db.query(User).filter(User.is_active == True).first()
        assert user is not None, "Se requiere al menos un usuario activo en BD local"

        customer = db.query(Customer).filter(Customer.company_id == user.company_id).first()
        vehicle = db.query(Vehicle).filter(Vehicle.company_id == user.company_id).first()
        assert customer and vehicle, "Se requiere cliente y vehículo en BD local"

        reason = await create_service_reason(
            ServiceReasonCreate(reason="AUT269_Motivo_Test", duration_minutes=45),
            db=db,
            current_user=user,
        )
        created_reason_ids.append(reason.reason_id)

        subtype = await create_service_subtype(
            ServiceSubtypeCreate(reason_id=reason.reason_id, name="AUT269_Subtipo_1"),
            db=db,
            current_user=user,
        )

        # 1. Crear orden sin cita con items (incluyendo subtype, customer_comments, internal_observations, priority)
        order = await create_order(
            CreateOrder(
                c_order_id="AUT269-TEST-001",
                order_date=datetime.now(timezone.utc),
                customer_id=customer.customer_id,
                vehicle_id=vehicle.vehicle_id,
                priority_id=2,
                items=[
                    OrderItemCreate(
                        reason_id=reason.reason_id,
                        subtype_id=subtype.subtype_id,
                        customer_comments="Cliente reporta ruido",
                        internal_observations="Revisar balatas",
                        priority_id=2,
                    )
                ],
            ),
            db=db,
            current_user=user,
        )
        created_order_ids.append(order.order_id)

        items = db.query(OrderItem).filter(OrderItem.order_id == order.order_id).all()
        assert len(items) == 1
        assert items[0].reason_id == reason.reason_id
        assert items[0].subtype_id == subtype.subtype_id
        assert items[0].customer_comments == "Cliente reporta ruido"
        assert items[0].internal_observations == "Revisar balatas"

        # 2. Sincronizar items vía PUT /orders/{order_id}/items (agregar otro motivo repetido sin subtipo)
        synced = await sync_order_items(
            order.order_id,
            [
                OrderItemCreate(
                    reason_id=reason.reason_id,
                    subtype_id=subtype.subtype_id,
                    customer_comments="Delantero",
                    priority_id=2,
                ),
                OrderItemCreate(
                    reason_id=reason.reason_id,
                    subtype_id=None,
                    customer_comments="Trasero",
                    internal_observations="Posible fuga",
                    priority_id=3,
                ),
            ],
            db=db,
            current_user=user,
        )
        assert len(synced) == 2
        assert synced[1].subtype_id is None
        assert synced[1].internal_observations == "Posible fuga"
        assert synced[1].priority_id == 3

        # 3. Rechazar subtype que no pertenece al reason_id (o reason_id inválido)
        try:
            await sync_order_items(
                order.order_id,
                [OrderItemCreate(reason_id=999999, subtype_id=None)],
                db=db,
                current_user=user,
            )
            assert False, "Debió fallar con reason_id inválido"
        except HTTPException as exc:
            assert exc.status_code == 400

        print("ALL AUT-269 BACKEND TESTS PASSED!")
    finally:
        for oid in created_order_ids:
            o = db.query(Order).filter(Order.order_id == oid).first()
            if o:
                db.delete(o)
        db.commit()
        for rid in created_reason_ids:
            r = db.query(ServiceReason).filter(ServiceReason.reason_id == rid).first()
            if r:
                db.delete(r)
        db.commit()
        db.close()


if __name__ == "__main__":
    asyncio.run(run_tests())
