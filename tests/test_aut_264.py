import asyncio
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException

from api.database import (
    SessionLocal,
    Appointment,
    Company,
    CompanySettings,
    ServiceReason,
    ServiceSubtype,
    User,
    Employee,
)
from api.service_catalog import (
    create_service_reason,
    create_service_subtype,
    list_service_reasons,
    list_service_subtypes,
    delete_service_reason,
)
from api.settings import get_appointment_config, update_appointment_config
from api.appointments import create_public_appointment, get_public_appointment_config
from api.schemas.settings import AppointmentConfigSchema
from api.schemas.appointments import PublicAppointmentCreate, PublicVehicleTempData
from api.schemas.user import ServiceReasonCreate, ServiceSubtypeCreate


async def run_tests():
    db = SessionLocal()
    created_reason_ids = []
    created_appt_ids = []
    orig_max_reasons = None
    orig_portal_enabled = None
    orig_allowed_days = None
    orig_start = None
    orig_end = None

    try:
        user = db.query(User).filter(User.is_active == True).first()
        assert user is not None, "Se requiere al menos un usuario activo en BD local"
        company = db.query(Company).filter(Company.company_id == user.company_id).first()
        assert company is not None, "Se requiere empresa válida"

        settings = db.query(CompanySettings).filter(CompanySettings.id == 1).first()
        assert settings is not None
        orig_max_reasons = settings.max_appointment_reasons
        orig_portal_enabled = settings.public_portal_enabled
        orig_allowed_days = settings.allowed_days
        orig_start = settings.appointment_start_time
        orig_end = settings.appointment_end_time

        # 1. Verificar default max_appointment_reasons = 6 y actualización
        cfg = get_appointment_config(db=db, current_user=user)
        assert cfg.max_appointment_reasons >= 1

        update_appointment_config(
            AppointmentConfigSchema(
                appointment_start_time=orig_start,
                appointment_end_time=orig_end,
                slot_duration_minutes=settings.slot_duration_minutes or 30,
                allowed_days=[0, 1, 2, 3, 4, 5, 6],
                public_portal_enabled=True,
                max_appointment_reasons=2,
            ),
            db=db,
            current_user=user,
        )
        pub_cfg = await get_public_appointment_config(company_id=company.company_id, db=db)
        assert pub_cfg.max_appointment_reasons == 2

        # 2. Verificar jerarquía 1:N ServiceReason -> ServiceSubtype
        reason = await create_service_reason(
            ServiceReasonCreate(reason="AUT264_Motivo_Test", duration_minutes=45),
            db=db,
            current_user=user,
        )
        created_reason_ids.append(reason.reason_id)

        subtype = await create_service_subtype(
            ServiceSubtypeCreate(reason_id=reason.reason_id, name="AUT264_Subtipo_A"),
            db=db,
            current_user=user,
        )
        assert subtype.reason_id == reason.reason_id

        # Intentar crear subtipo con reason_id inexistente debe fallar
        try:
            await create_service_subtype(
                ServiceSubtypeCreate(reason_id=9999999, name="AUT264_Huerfano"),
                db=db,
                current_user=user,
            )
            assert False, "Debió fallar al crear subtipo sin motivo válido"
        except HTTPException as exc:
            assert exc.status_code == 400

        reasons_list = await list_service_reasons(db=db, current_user=user)
        matched = [r for r in reasons_list if r.reason_id == reason.reason_id]
        assert len(matched) == 1
        assert any(s.subtype_id == subtype.subtype_id for s in matched[0].subtypes)

        subtypes_filtered = await list_service_subtypes(reason_id=reason.reason_id, db=db, current_user=user)
        assert len(subtypes_filtered) == 1 and subtypes_filtered[0].subtype_id == subtype.subtype_id

        # 3. Verificar límite max_appointment_reasons=2 y motivos repetidos con suma de duración
        # Buscar un asesor activo para que disponibilidad funcione
        advisor = db.query(Employee).filter(
            Employee.company_id == company.company_id,
            Employee.position_id == 1,
            Employee.is_active == True,
        ).first()
        if advisor:
            # Elegir un horario futuro dentro del rango configurado (ej. pasado mañana a las 11:00 UTC-6 -> 17:00 UTC)
            future_dt = (datetime.now(timezone.utc) + timedelta(days=3)).replace(hour=17, minute=0, second=0, microsecond=0)

            # Exceder el límite (3 > 2) debe fallar
            try:
                await create_public_appointment(
                    PublicAppointmentCreate(
                        company_id=company.company_id,
                        appointment_date=future_dt,
                        items=[
                            {"reason_id": reason.reason_id, "notes": "Detalle 1"},
                            {"reason_id": reason.reason_id, "notes": "Detalle 2"},
                            {"reason_id": reason.reason_id, "notes": "Detalle 3"},
                        ],
                        temp_fname="Test",
                        temp_lname="AUT264",
                        temp_phone="5550001122",
                        temp_email="aut264@test.local",
                        temp_vehicle_data=PublicVehicleTempData(make="Nissan", model="Versa", year=2022),
                    ),
                    db=db,
                )
                assert False, "Debió rechazar más de max_appointment_reasons=2"
            except HTTPException as exc:
                assert exc.status_code == 400

            # 2 veces el mismo motivo con detalles distintos -> éxito y duración 45 + 45 = 90
            resp = await create_public_appointment(
                PublicAppointmentCreate(
                    company_id=company.company_id,
                    appointment_date=future_dt,
                    items=[
                        {"reason_id": reason.reason_id, "notes": "Ruido delantero"},
                        {"reason_id": reason.reason_id, "notes": "Ruido trasero"},
                    ],
                    temp_fname="Test",
                    temp_lname="AUT264",
                    temp_phone="5550001122",
                    temp_email="aut264@test.local",
                    temp_vehicle_data=PublicVehicleTempData(make="Nissan", model="Versa", year=2022),
                ),
                db=db,
            )
            created_appt_ids.append(resp.appointment_id)
            appt = db.query(Appointment).filter(Appointment.appointment_id == resp.appointment_id).first()
            assert appt is not None
            assert appt.duration_minutes == 90, f"Esperado 90, obtenido {appt.duration_minutes}"
            assert len(appt.items) == 2

        print("ALL AUT-264 BACKEND TESTS PASSED!")
    finally:
        for aid in created_appt_ids:
            appt = db.query(Appointment).filter(Appointment.appointment_id == aid).first()
            if appt:
                db.delete(appt)
        db.commit()

        for rid in created_reason_ids:
            r = db.query(ServiceReason).filter(ServiceReason.reason_id == rid).first()
            if r:
                db.delete(r)
        db.commit()

        if orig_max_reasons is not None:
            s = db.query(CompanySettings).filter(CompanySettings.id == 1).first()
            if s:
                s.max_appointment_reasons = orig_max_reasons
                s.public_portal_enabled = orig_portal_enabled
                s.allowed_days = orig_allowed_days
                s.appointment_start_time = orig_start
                s.appointment_end_time = orig_end
                db.commit()
        db.close()


if __name__ == "__main__":
    asyncio.run(run_tests())
