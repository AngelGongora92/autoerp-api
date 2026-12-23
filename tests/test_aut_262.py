import asyncio
from datetime import datetime, timezone

from api.database import (
    SessionLocal,
    Appointment,
    AppointmentItem,
    Company,
    Model,
    Order,
    OrderItem,
    ServiceReason,
    ServiceSubtype,
    User,
    Vehicle,
    Customer,
)
from api.service_catalog import (
    create_service_reason,
    create_service_subtype,
    list_service_reasons,
    list_service_subtypes,
)
from api.orders import create_order, get_order_by_id
from api.schemas.user import (
    CreateOrder,
    OrderResponseNested,
    ServiceReasonCreate,
    ServiceSubtypeCreate,
)


def test_aut_262_multi_tenant_reasons_subtypes_and_order_items():
    db = SessionLocal()
    created_subtype_id = None
    created_reason_ids = []
    created_appt_id = None
    created_order_id = None
    created_customer_id = None
    created_vehicle_id = None

    try:
        companies = db.query(Company).order_by(Company.company_id).all()
        assert len(companies) >= 2, "Se requieren al menos 2 empresas para validar aislamiento multi-tenant"
        c1, c2 = companies[0], companies[1]

        user1 = db.query(User).filter(User.company_id == c1.company_id).first()
        assert user1 is not None, "Debe existir un usuario en la empresa 1"
        user2 = db.query(User).filter(User.company_id == c2.company_id).first()
        if not user2:
            # Simular usuario de empresa 2 en memoria si no existe en BD local
            class FakeUser:
                company_id = c2.company_id
                user_id = 999999
            user2 = FakeUser()

        # 1. Crear subtipo en empresa 1
        st = asyncio.run(
            create_service_subtype(
                payload=ServiceSubtypeCreate(name="Preventivo AUT-262"),
                db=db,
                current_user=user1,
            )
        )
        created_subtype_id = st.subtype_id
        assert st.company_id == c1.company_id

        # 2. Crear motivo SIN subtipo (subtype_id=None) en empresa 1 -> no debe fallar
        r_no_sub = asyncio.run(
            create_service_reason(
                payload=ServiceReasonCreate(
                    reason="Servicio Sin Subtipo AUT-262",
                    duration_minutes=45,
                    subtype_id=None,
                ),
                db=db,
                current_user=user1,
            )
        )
        created_reason_ids.append(r_no_sub.reason_id)
        assert r_no_sub.subtype_id is None

        # 3. Crear motivo con el MISMO nombre en empresa 1 y empresa 2 -> permitido por tenant
        r1 = asyncio.run(
            create_service_reason(
                payload=ServiceReasonCreate(
                    reason="Motivo Compartido Nombre AUT-262",
                    duration_minutes=90,
                    subtype_id=created_subtype_id,
                ),
                db=db,
                current_user=user1,
            )
        )
        created_reason_ids.append(r1.reason_id)

        r2 = asyncio.run(
            create_service_reason(
                payload=ServiceReasonCreate(
                    reason="Motivo Compartido Nombre AUT-262",
                    duration_minutes=30,
                    subtype_id=None,
                ),
                db=db,
                current_user=user2,
            )
        )
        created_reason_ids.append(r2.reason_id)

        list_c1 = asyncio.run(list_service_reasons(db=db, current_user=user1))
        list_c2 = asyncio.run(list_service_reasons(db=db, current_user=user2))
        assert any(r.reason_id == r1.reason_id for r in list_c1)
        assert not any(r.reason_id == r2.reason_id for r in list_c1)
        assert any(r.reason_id == r2.reason_id for r in list_c2)
        assert not any(r.reason_id == r1.reason_id for r in list_c2)

        subtypes_c1 = asyncio.run(list_service_subtypes(db=db, current_user=user1))
        assert any(s.subtype_id == created_subtype_id for s in subtypes_c1)

        # 4. Verificar conversión Cita -> Orden y nuevos campos de OrderItem
        cust = Customer(
            company_id=c1.company_id,
            fname="Test262",
            lname="Cliente",
            phone="5511002200",
            email="aut262@example.com",
            is_company=False,
        )
        db.add(cust)
        db.commit()
        db.refresh(cust)
        created_customer_id = cust.customer_id

        model = db.query(Model).first()
        veh = Vehicle(
            customer_id=created_customer_id,
            model_id=model.model_id,
            year=2024,
            plate="AUT-262",
            vin="1HGBH41JXMN109262",
            mileage=10000,
            color_id=1,
            motor_id=1,
            transmission_id=1,
            cylinders=4,
            liters=2.0,
            v_type_id=1,
            company_id=c1.company_id,
        )
        db.add(veh)
        db.commit()
        db.refresh(veh)
        created_vehicle_id = veh.vehicle_id

        appt = Appointment(
            company_id=c1.company_id,
            customer_id=created_customer_id,
            vehicle_id=created_vehicle_id,
            appointment_date=datetime.now(timezone.utc),
            status_id=2,
        )
        db.add(appt)
        db.flush()

        appt_item = AppointmentItem(
            appointment_id=appt.appointment_id,
            reason_id=r1.reason_id,
            notes="Comentario del cliente desde cita",
        )
        db.add(appt_item)
        db.commit()
        created_appt_id = appt.appointment_id

        new_order = asyncio.run(
            create_order(
                order_data=CreateOrder(
                    c_order_id="ORD-AUT262-TEST",
                    order_date=datetime.now(timezone.utc),
                    customer_id=created_customer_id,
                    vehicle_id=created_vehicle_id,
                    appointment_id=created_appt_id,
                ),
                db=db,
                current_user=user1,
            )
        )
        created_order_id = new_order.order_id

        # Agregar detalles/observaciones internas al order_item generado
        oi = db.query(OrderItem).filter(OrderItem.order_id == created_order_id).first()
        assert oi is not None
        oi.details = "Revisión de bujías y filtros"
        oi.internal_observations = "Revisar desgaste en banda"
        db.commit()

        user1_id = user1.user_id
        db.expunge_all()
        user1 = db.query(User).filter(User.user_id == user1_id).first()

        fetched = asyncio.run(get_order_by_id(order_id=created_order_id, db=db, current_user=user1))
        serialized = OrderResponseNested.model_validate(fetched)
        assert len(serialized.items) == 1
        item_out = serialized.items[0]
        assert item_out.subtype_id == created_subtype_id
        assert item_out.subtype is not None and item_out.subtype.name == "Preventivo AUT-262"
        assert item_out.customer_comments == "Comentario del cliente desde cita"
        assert item_out.details == "Revisión de bujías y filtros"
        assert item_out.internal_observations == "Revisar desgaste en banda"
        assert item_out.priority is not None

        print("AUT-262 BE tests PASSED successfully!")
    finally:
        db.rollback()
        if created_appt_id:
            appt_row = db.query(Appointment).filter(Appointment.appointment_id == created_appt_id).first()
            if appt_row:
                appt_row.order_id = None
                db.commit()
        if created_order_id:
            db.query(OrderItem).filter(OrderItem.order_id == created_order_id).delete()
            db.query(Order).filter(Order.order_id == created_order_id).delete()
        if created_appt_id:
            db.query(AppointmentItem).filter(AppointmentItem.appointment_id == created_appt_id).delete()
            db.query(Appointment).filter(Appointment.appointment_id == created_appt_id).delete()
        if created_vehicle_id:
            db.query(Vehicle).filter(Vehicle.vehicle_id == created_vehicle_id).delete()
        if created_customer_id:
            db.query(Customer).filter(Customer.customer_id == created_customer_id).delete()
        for rid in created_reason_ids:
            db.query(ServiceReason).filter(ServiceReason.reason_id == rid).delete()
        if created_subtype_id:
            db.query(ServiceSubtype).filter(ServiceSubtype.subtype_id == created_subtype_id).delete()
        db.commit()
        db.close()


if __name__ == "__main__":
    test_aut_262_multi_tenant_reasons_subtypes_and_order_items()
