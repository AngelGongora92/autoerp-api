import asyncio
from datetime import datetime, timezone

from api.database import (
    SessionLocal,
    AppointmentReason,
    Customer,
    Employee,
    Model,
    Order,
    OrderItem,
    User,
    Vehicle,
)
from api.orders import get_order_by_id
from api.schemas.user import OrderResponseNested


def test_aut_254_get_order_by_id_nested():
    db = SessionLocal()
    created_customer_id = None
    created_vehicle_id = None
    created_order_id = None
    created_advisor_id = None
    created_mechanic_id = None

    try:
        user = db.query(User).filter(User.company_id.isnot(None)).first()
        assert user is not None, "Debe existir al menos un usuario en la BD"
        company_id = user.company_id

        advisor = db.query(Employee).filter(
            Employee.company_id == company_id,
            Employee.is_active == True,
        ).first()
        if not advisor:
            advisor = Employee(
                fname="Asesor",
                lname1="Test254",
                email="asesor_test254@example.com",
                position_id=1,
                company_id=company_id,
                is_active=True,
            )
            db.add(advisor)
            db.commit()
            db.refresh(advisor)
            created_advisor_id = advisor.employee_id

        mechanic = db.query(Employee).filter(
            Employee.company_id == company_id,
            Employee.is_active == True,
        ).first()
        assert mechanic is not None

        cust = Customer(
            company_id=company_id,
            fname="Luis",
            lname="Mendoza",
            phone="5599887766",
            email="aut254_test@example.com",
            is_company=False,
        )
        db.add(cust)
        db.commit()
        db.refresh(cust)
        created_customer_id = cust.customer_id

        model = db.query(Model).first()
        assert model is not None, "Debe existir al menos un modelo de vehículo"

        veh = Vehicle(
            customer_id=created_customer_id,
            model_id=model.model_id,
            year=2023,
            plate="AUT-254",
            vin="1HGBH41JXMN109254",
            mileage=32000,
            color_id=1,
            motor_id=1,
            transmission_id=1,
            cylinders=4,
            liters=2.0,
            v_type_id=1,
            company_id=company_id,
        )
        db.add(veh)
        db.commit()
        db.refresh(veh)
        created_vehicle_id = veh.vehicle_id

        order = Order(
            company_id=company_id,
            c_order_id="ORD-AUT254-TEST",
            order_date=datetime.now(timezone.utc),
            customer_id=created_customer_id,
            vehicle_id=created_vehicle_id,
            advisor_id=advisor.employee_id,
            mechanic_id=mechanic.employee_id,
            c_mileage=32000,
            fuel_level=4,
            service_bay="Bahía Test",
        )
        db.add(order)
        db.commit()
        db.refresh(order)
        created_order_id = order.order_id

        reason = db.query(AppointmentReason).first()
        order_item = OrderItem(
            order_id=created_order_id,
            reason_id=reason.reason_id if reason else None,
            custom_description="Servicio de prueba AUT-254",
            notes="Revisar frenos",
            quantity=1.0,
        )
        db.add(order_item)
        db.commit()

        # Limpiar identity map para validar carga real desde BD con joinedload/selectinload
        user_id = user.user_id
        db.expunge_all()
        user = db.query(User).filter(User.user_id == user_id).first()

        result = asyncio.run(
            get_order_by_id(order_id=created_order_id, db=db, current_user=user)
        )
        serialized = OrderResponseNested.model_validate(result)

        assert serialized.customer is not None, "customer debe estar poblado"
        assert serialized.customer.fname == "Luis"
        assert serialized.customer.email == "aut254_test@example.com"

        assert serialized.vehicle is not None, "vehicle debe estar poblado"
        assert serialized.vehicle.plate == "AUT-254"
        assert serialized.vehicle.vin == "1HGBH41JXMN109254"
        assert serialized.vehicle.model is not None
        assert serialized.vehicle.model.make is not None
        assert serialized.vehicle.motor is not None

        assert serialized.advisor is not None, "advisor debe estar poblado"
        assert serialized.mechanic is not None, "mechanic debe estar poblado"
        assert len(serialized.items) == 1
        assert serialized.items[0].custom_description == "Servicio de prueba AUT-254"

        print("AUT-254 BE tests PASSED successfully!")
    finally:
        db.rollback()
        if created_order_id:
            db.query(OrderItem).filter(OrderItem.order_id == created_order_id).delete()
            db.query(Order).filter(Order.order_id == created_order_id).delete()
        if created_vehicle_id:
            db.query(Vehicle).filter(Vehicle.vehicle_id == created_vehicle_id).delete()
        if created_customer_id:
            db.query(Customer).filter(Customer.customer_id == created_customer_id).delete()
        if created_advisor_id:
            db.query(Employee).filter(Employee.employee_id == created_advisor_id).delete()
        db.commit()
        db.close()


if __name__ == "__main__":
    test_aut_254_get_order_by_id_nested()
