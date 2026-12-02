import asyncio
from datetime import datetime, timezone

from api.database import (
    SessionLocal,
    Appointment,
    Customer,
    Order,
    User,
    Vehicle,
    Model,
    Make,
)
from api.customers import search_customers
from api.orders import create_order
from api.schemas.user import CreateOrder


def test_aut_252_search_email_and_order_appointment_link():
    db = SessionLocal()
    created_customer_id = None
    created_vehicle_id = None
    created_appt_id = None
    created_order_id = None

    try:
        user = db.query(User).filter(User.company_id.isnot(None)).first()
        assert user is not None, "Debe existir al menos un usuario en la BD"
        company_id = user.company_id

        # 1. Crear cliente de prueba con correo único
        unique_email = "aut252_test_search@example.com"
        cust = Customer(
            company_id=company_id,
            fname="Elena",
            lname="Vargas",
            phone="5511223344",
            email=unique_email,
            is_company=False,
        )
        db.add(cust)
        db.commit()
        db.refresh(cust)
        created_customer_id = cust.customer_id

        # Buscar por email completo (insensible a mayúsculas)
        res_exact = asyncio.run(
            search_customers(
                email="AUT252_TEST_SEARCH@EXAMPLE.COM",
                db=db,
                current_user=user,
            )
        )
        assert any(c.customer_id == created_customer_id for c in res_exact), (
            "search_customers debe encontrar al cliente por email exacto"
        )

        # Buscar por email parcial
        res_partial = asyncio.run(
            search_customers(
                email="aut252_test",
                db=db,
                current_user=user,
            )
        )
        assert any(c.customer_id == created_customer_id for c in res_partial), (
            "search_customers debe encontrar al cliente por email parcial"
        )

        # 2. Crear vehículo asociado al cliente para vincularlo a la orden
        model = db.query(Model).first()
        assert model is not None, "Debe existir al menos un modelo de vehículo en la BD"
        veh = Vehicle(
            customer_id=created_customer_id,
            model_id=model.model_id,
            year=2022,
            plate="AUT-252",
            vin="1HGBH41JXMN109252",
            mileage=50000,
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

        # 3. Crear cita web confirmada (status_id=2) con datos temporales y sin customer_id / vehicle_id
        appt = Appointment(
            company_id=company_id,
            appointment_date=datetime.now(timezone.utc),
            status_id=2,
            customer_id=None,
            vehicle_id=None,
            temp_fname="Elena",
            temp_lname="Vargas",
            temp_phone="5511223344",
            temp_email=unique_email,
            temp_vehicle_data={"make": "Honda", "model": "Civic", "year": 2022, "plate": "AUT-252"},
        )
        db.add(appt)
        db.commit()
        db.refresh(appt)
        created_appt_id = appt.appointment_id

        # 4. Crear orden vinculando la cita
        order_payload = CreateOrder(
            c_order_id="ORD-AUT252-TEST",
            order_date=datetime.now(timezone.utc),
            customer_id=created_customer_id,
            vehicle_id=created_vehicle_id,
            appointment_id=created_appt_id,
        )
        new_order = asyncio.run(
            create_order(order_data=order_payload, db=db, current_user=user)
        )
        created_order_id = new_order.order_id

        db.refresh(appt)
        assert appt.status_id == 4, f"Esperado status_id=4 (atendida), obtenido {appt.status_id}"
        assert appt.order_id == created_order_id
        assert appt.customer_id == created_customer_id
        assert appt.vehicle_id == created_vehicle_id

        print("AUT-252 BE tests PASSED successfully!")
    finally:
        db.rollback()
        if created_appt_id:
            appt_row = db.query(Appointment).filter(Appointment.appointment_id == created_appt_id).first()
            if appt_row:
                appt_row.order_id = None
                db.commit()
        if created_order_id:
            db.query(Order).filter(Order.order_id == created_order_id).delete()
        if created_appt_id:
            db.query(Appointment).filter(Appointment.appointment_id == created_appt_id).delete()
        if created_vehicle_id:
            db.query(Vehicle).filter(Vehicle.vehicle_id == created_vehicle_id).delete()
        if created_customer_id:
            db.query(Customer).filter(Customer.customer_id == created_customer_id).delete()
        db.commit()
        db.close()


if __name__ == "__main__":
    test_aut_252_search_email_and_order_appointment_link()
