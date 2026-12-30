import asyncio
from datetime import datetime, timezone
from fastapi import HTTPException

from api.database import (
    SessionLocal,
    Customer,
    Order,
    OrderItem,
    ServiceReason,
    User,
    Vehicle,
)
from api.orders import create_order
from api.service_catalog import (
    create_service_reason,
    create_service_subtype,
    sync_subtype_questions,
    list_subtype_questions,
    list_service_reasons,
)
from api.schemas.user import (
    CreateOrder,
    OrderItemCreate,
    OrderItemQuestionAnswer,
    ServiceReasonCreate,
    ServiceSubtypeCreate,
    ServiceSubtypeQuestionInput,
)


async def run_tests():
    db = SessionLocal()
    created_order_ids = []
    created_reason_ids = []
    try:
        user = db.query(User).filter(User.is_active == True).first()
        assert user is not None, "Se requiere al menos un usuario activo"
        customer = db.query(Customer).filter(Customer.company_id == user.company_id).first()
        vehicle = db.query(Vehicle).filter(Vehicle.company_id == user.company_id).first()
        assert customer and vehicle, "Se requiere cliente y vehículo"

        # 1. Crear motivo con require_subtype=True y subtipo con has_questionnaire=True
        reason = await create_service_reason(
            ServiceReasonCreate(reason="AUT263_Diagnostico", duration_minutes=60, require_subtype=True),
            db=db,
            current_user=user,
        )
        created_reason_ids.append(reason.reason_id)
        assert reason.require_subtype is True

        subtype = await create_service_subtype(
            ServiceSubtypeCreate(reason_id=reason.reason_id, name="Suspensión", has_questionnaire=True),
            db=db,
            current_user=user,
        )
        assert subtype.has_questionnaire is True

        # 2. Sincronizar preguntas de distintos tipos (incluyendo textarea y mandatory)
        questions = await sync_subtype_questions(
            subtype.subtype_id,
            [
                ServiceSubtypeQuestionInput(
                    label="¿Suena al pasar topes?",
                    input_type="checkbox",
                    is_mandatory=True,
                ),
                ServiceSubtypeQuestionInput(
                    label="Describe el ruido",
                    input_type="textarea",
                    description="Indica si es metálico o golpeteo",
                    picture_upload=True,
                    is_mandatory=False,
                ),
            ],
            db=db,
            current_user=user,
        )
        assert len(questions) == 2
        assert questions[0].input_type == "checkbox" and questions[0].is_mandatory is True
        assert questions[1].input_type == "textarea" and questions[1].picture_upload is True

        fetched_q = await list_subtype_questions(subtype.subtype_id, db=db, current_user=user)
        assert len(fetched_q) == 2

        # Verificar que list_service_reasons trae subtypes + questions
        reasons_tree = await list_service_reasons(db=db, current_user=user)
        matched_r = next(r for r in reasons_tree if r.reason_id == reason.reason_id)
        assert len(matched_r.subtypes[0].questions) == 2

        # 3. Intentar crear orden sin subtipo cuando require_subtype=True -> debe fallar (400)
        try:
            await create_order(
                CreateOrder(
                    c_order_id="AUT263-ERR-1",
                    order_date=datetime.now(timezone.utc),
                    customer_id=customer.customer_id,
                    vehicle_id=vehicle.vehicle_id,
                    items=[OrderItemCreate(reason_id=reason.reason_id, subtype_id=None)],
                ),
                db=db,
                current_user=user,
            )
            assert False, "Debió fallar sin subtype_id"
        except HTTPException as exc:
            assert exc.status_code == 400
            db.rollback()

        # 4. Intentar crear orden sin responder pregunta obligatoria -> debe fallar (400)
        try:
            await create_order(
                CreateOrder(
                    c_order_id="AUT263-ERR-2",
                    order_date=datetime.now(timezone.utc),
                    customer_id=customer.customer_id,
                    vehicle_id=vehicle.vehicle_id,
                    items=[
                        OrderItemCreate(
                            reason_id=reason.reason_id,
                            subtype_id=subtype.subtype_id,
                            questionnaire_answers=[],
                        )
                    ],
                ),
                db=db,
                current_user=user,
            )
            assert False, "Debió fallar sin responder pregunta obligatoria"
        except HTTPException as exc:
            assert exc.status_code == 400
            db.rollback()

        # 5. Crear orden respondiendo pregunta obligatoria -> éxito y persistencia JSONB
        order = await create_order(
            CreateOrder(
                c_order_id="AUT263-OK-1",
                order_date=datetime.now(timezone.utc),
                customer_id=customer.customer_id,
                vehicle_id=vehicle.vehicle_id,
                items=[
                    OrderItemCreate(
                        reason_id=reason.reason_id,
                        subtype_id=subtype.subtype_id,
                        questionnaire_answers=[
                            OrderItemQuestionAnswer(
                                question_id=questions[0].question_id,
                                label=questions[0].label,
                                input_type="checkbox",
                                answer=True,
                            ),
                            OrderItemQuestionAnswer(
                                question_id=questions[1].question_id,
                                label=questions[1].label,
                                input_type="textarea",
                                answer="Golpeteo en rueda delantera derecha",
                            ),
                        ],
                    )
                ],
            ),
            db=db,
            current_user=user,
        )
        created_order_ids.append(order.order_id)

        saved_item = db.query(OrderItem).filter(OrderItem.order_id == order.order_id).first()
        assert saved_item is not None
        assert len(saved_item.questionnaire_answers) == 2
        assert saved_item.questionnaire_answers[0]["answer"] is True
        assert saved_item.questionnaire_answers[1]["answer"] == "Golpeteo en rueda delantera derecha"

        print("ALL AUT-263 BACKEND TESTS PASSED!")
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
