from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional

from api.auth_deps import get_current_user
from api.database import get_db, ServiceReason, ServiceSubtype, ServiceSubtypeQuestion, User
from api.schemas.user import (
    ServiceReasonCreate,
    ServiceReasonResponse,
    ServiceReasonUpdate,
    ServiceSubtypeCreate,
    ServiceSubtypeResponse,
    ServiceSubtypeUpdate,
    ServiceSubtypeQuestionInput,
    ServiceSubtypeQuestionResponse,
)

ALLOWED_QUESTION_TYPES = {"checkbox", "text", "textarea", "numeric", "slider"}

reasons_router = APIRouter()
subtypes_router = APIRouter()


def _validate_reason_for_company(db: Session, reason_id: int, company_id: int) -> int:
    reason_obj = db.scalar(
        select(ServiceReason).where(
            ServiceReason.reason_id == reason_id,
            ServiceReason.company_id == company_id,
        )
    )
    if not reason_obj:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El motivo padre seleccionado no existe o no pertenece a la empresa.",
        )
    return reason_obj.reason_id


# --- Service Reasons (Catálogo por Tenant) ---

@reasons_router.get("/", response_model=List[ServiceReasonResponse])
async def list_service_reasons(
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = (
        select(ServiceReason)
        .options(joinedload(ServiceReason.subtypes).joinedload(ServiceSubtype.questions))
        .where(ServiceReason.company_id == current_user.company_id)
    )
    if not include_inactive:
        stmt = stmt.where(ServiceReason.is_active == True)
    stmt = stmt.order_by(ServiceReason.reason_id)
    return db.scalars(stmt).unique().all()


@reasons_router.post("/", response_model=ServiceReasonResponse, status_code=status.HTTP_201_CREATED)
async def create_service_reason(
    payload: ServiceReasonCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    clean_reason = payload.reason.strip()
    if not clean_reason:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El nombre del motivo es obligatorio.")

    existing = db.scalar(
        select(ServiceReason).where(
            ServiceReason.company_id == current_user.company_id,
            func.lower(ServiceReason.reason) == clean_reason.lower(),
        )
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un motivo/servicio con ese nombre en tu taller.",
        )

    new_reason = ServiceReason(
        company_id=current_user.company_id,
        reason=clean_reason,
        duration_minutes=payload.duration_minutes or 60,
        require_subtype=bool(payload.require_subtype),
        is_active=True if payload.is_active is None else payload.is_active,
    )
    db.add(new_reason)
    db.commit()
    db.refresh(new_reason)
    return db.scalar(
        select(ServiceReason)
        .options(joinedload(ServiceReason.subtypes).joinedload(ServiceSubtype.questions))
        .where(ServiceReason.reason_id == new_reason.reason_id)
    )


@reasons_router.put("/{reason_id}", response_model=ServiceReasonResponse)
async def update_service_reason(
    reason_id: int,
    payload: ServiceReasonUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reason_obj = db.scalar(
        select(ServiceReason).where(
            ServiceReason.reason_id == reason_id,
            ServiceReason.company_id == current_user.company_id,
        )
    )
    if not reason_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Motivo/servicio no encontrado.")

    data = payload.model_dump(exclude_unset=True)
    if "reason" in data and data["reason"] is not None:
        clean_reason = data["reason"].strip()
        if not clean_reason:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El nombre no puede estar vacío.")
        dup = db.scalar(
            select(ServiceReason).where(
                ServiceReason.company_id == current_user.company_id,
                func.lower(ServiceReason.reason) == clean_reason.lower(),
                ServiceReason.reason_id != reason_id,
            )
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya existe otro motivo/servicio con ese nombre en tu taller.",
            )
        reason_obj.reason = clean_reason

    if "duration_minutes" in data and data["duration_minutes"] is not None:
        reason_obj.duration_minutes = data["duration_minutes"]
    if "require_subtype" in data and data["require_subtype"] is not None:
        reason_obj.require_subtype = data["require_subtype"]
    if "is_active" in data and data["is_active"] is not None:
        reason_obj.is_active = data["is_active"]

    db.commit()
    return db.scalar(
        select(ServiceReason)
        .options(joinedload(ServiceReason.subtypes).joinedload(ServiceSubtype.questions))
        .where(ServiceReason.reason_id == reason_id)
    )


@reasons_router.delete("/{reason_id}")
async def delete_service_reason(
    reason_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reason_obj = db.scalar(
        select(ServiceReason).where(
            ServiceReason.reason_id == reason_id,
            ServiceReason.company_id == current_user.company_id,
        )
    )
    if not reason_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Motivo/servicio no encontrado.")
    db.delete(reason_obj)
    db.commit()
    return {"message": "Motivo/servicio eliminado exitosamente."}


# --- Service Subtypes (Catálogo por Tenant, dependientes 1:N de ServiceReason) ---

@subtypes_router.get("/", response_model=List[ServiceSubtypeResponse])
async def list_service_subtypes(
    reason_id: Optional[int] = None,
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = (
        select(ServiceSubtype)
        .options(joinedload(ServiceSubtype.questions))
        .where(ServiceSubtype.company_id == current_user.company_id)
    )
    if reason_id is not None:
        stmt = stmt.where(ServiceSubtype.reason_id == reason_id)
    if not include_inactive:
        stmt = stmt.where(ServiceSubtype.is_active == True)
    stmt = stmt.order_by(ServiceSubtype.subtype_id)
    return db.scalars(stmt).unique().all()


@subtypes_router.post("/", response_model=ServiceSubtypeResponse, status_code=status.HTTP_201_CREATED)
async def create_service_subtype(
    payload: ServiceSubtypeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    clean_name = payload.name.strip()
    if not clean_name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El nombre del subtipo es obligatorio.")

    validated_reason_id = _validate_reason_for_company(db, payload.reason_id, current_user.company_id)

    existing = db.scalar(
        select(ServiceSubtype).where(
            ServiceSubtype.reason_id == validated_reason_id,
            func.lower(ServiceSubtype.name) == clean_name.lower(),
        )
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un subtipo con ese nombre para este motivo.",
        )

    subtype = ServiceSubtype(
        company_id=current_user.company_id,
        reason_id=validated_reason_id,
        name=clean_name,
        has_questionnaire=bool(payload.has_questionnaire),
        is_active=True if payload.is_active is None else payload.is_active,
    )
    db.add(subtype)
    db.commit()
    return db.scalar(
        select(ServiceSubtype)
        .options(joinedload(ServiceSubtype.questions))
        .where(ServiceSubtype.subtype_id == subtype.subtype_id)
    )


@subtypes_router.put("/{subtype_id}", response_model=ServiceSubtypeResponse)
async def update_service_subtype(
    subtype_id: int,
    payload: ServiceSubtypeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subtype = db.scalar(
        select(ServiceSubtype).where(
            ServiceSubtype.subtype_id == subtype_id,
            ServiceSubtype.company_id == current_user.company_id,
        )
    )
    if not subtype:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subtipo no encontrado.")

    data = payload.model_dump(exclude_unset=True)
    target_reason_id = subtype.reason_id
    if "reason_id" in data and data["reason_id"] is not None:
        target_reason_id = _validate_reason_for_company(db, data["reason_id"], current_user.company_id)

    target_name = subtype.name
    if "name" in data and data["name"] is not None:
        clean_name = data["name"].strip()
        if not clean_name:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El nombre no puede estar vacío.")
        target_name = clean_name

    if "name" in data or "reason_id" in data:
        dup = db.scalar(
            select(ServiceSubtype).where(
                ServiceSubtype.reason_id == target_reason_id,
                func.lower(ServiceSubtype.name) == target_name.lower(),
                ServiceSubtype.subtype_id != subtype_id,
            )
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya existe otro subtipo con ese nombre para este motivo.",
            )
        subtype.reason_id = target_reason_id
        subtype.name = target_name

    if "has_questionnaire" in data and data["has_questionnaire"] is not None:
        subtype.has_questionnaire = data["has_questionnaire"]
    if "is_active" in data and data["is_active"] is not None:
        subtype.is_active = data["is_active"]

    db.commit()
    return db.scalar(
        select(ServiceSubtype)
        .options(joinedload(ServiceSubtype.questions))
        .where(ServiceSubtype.subtype_id == subtype_id)
    )


@subtypes_router.delete("/{subtype_id}")
async def delete_service_subtype(
    subtype_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subtype = db.scalar(
        select(ServiceSubtype).where(
            ServiceSubtype.subtype_id == subtype_id,
            ServiceSubtype.company_id == current_user.company_id,
        )
    )
    if not subtype:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subtipo no encontrado.")
    db.delete(subtype)
    db.commit()
    return {"message": "Subtipo eliminado exitosamente."}


# --- Preguntas de Cuestionario por Subtipo (AUT-263) ---

@subtypes_router.get("/{subtype_id}/questions", response_model=List[ServiceSubtypeQuestionResponse])
async def list_subtype_questions(
    subtype_id: int,
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subtype = db.scalar(
        select(ServiceSubtype).where(
            ServiceSubtype.subtype_id == subtype_id,
            ServiceSubtype.company_id == current_user.company_id,
        )
    )
    if not subtype:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subtipo no encontrado.")

    stmt = select(ServiceSubtypeQuestion).where(
        ServiceSubtypeQuestion.subtype_id == subtype_id,
        ServiceSubtypeQuestion.company_id == current_user.company_id,
    )
    if not include_inactive:
        stmt = stmt.where(ServiceSubtypeQuestion.is_active == True)
    stmt = stmt.order_by(ServiceSubtypeQuestion.position, ServiceSubtypeQuestion.question_id)
    return db.scalars(stmt).all()


@subtypes_router.put("/{subtype_id}/questions", response_model=List[ServiceSubtypeQuestionResponse])
async def sync_subtype_questions(
    subtype_id: int,
    questions: List[ServiceSubtypeQuestionInput],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subtype = db.scalar(
        select(ServiceSubtype).where(
            ServiceSubtype.subtype_id == subtype_id,
            ServiceSubtype.company_id == current_user.company_id,
        )
    )
    if not subtype:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subtipo no encontrado.")

    for q in questions:
        if not q.label or not q.label.strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Todas las preguntas deben tener texto.")
        if q.input_type not in ALLOWED_QUESTION_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Tipo de pregunta inválido: {q.input_type}",
            )

    existing_questions = {
        q.question_id: q
        for q in db.scalars(
            select(ServiceSubtypeQuestion).where(
                ServiceSubtypeQuestion.subtype_id == subtype_id,
                ServiceSubtypeQuestion.company_id == current_user.company_id,
            )
        ).all()
    }

    keep_ids = set()
    for idx, q_in in enumerate(questions):
        if q_in.question_id and q_in.question_id in existing_questions:
            q_obj = existing_questions[q_in.question_id]
            q_obj.label = q_in.label.strip()
            q_obj.input_type = q_in.input_type
            q_obj.position = idx
            q_obj.description = q_in.description.strip() if q_in.description else None
            q_obj.picture_upload = bool(q_in.picture_upload)
            q_obj.is_mandatory = bool(q_in.is_mandatory)
            q_obj.is_active = bool(q_in.is_active)
            keep_ids.add(q_obj.question_id)
        else:
            new_q = ServiceSubtypeQuestion(
                subtype_id=subtype_id,
                company_id=current_user.company_id,
                label=q_in.label.strip(),
                input_type=q_in.input_type,
                position=idx,
                description=q_in.description.strip() if q_in.description else None,
                picture_upload=bool(q_in.picture_upload),
                is_mandatory=bool(q_in.is_mandatory),
                is_active=bool(q_in.is_active),
            )
            db.add(new_q)

    for q_id, q_obj in existing_questions.items():
        if q_id not in keep_ids:
            db.delete(q_obj)

    db.commit()
    return db.scalars(
        select(ServiceSubtypeQuestion)
        .where(
            ServiceSubtypeQuestion.subtype_id == subtype_id,
            ServiceSubtypeQuestion.company_id == current_user.company_id,
            ServiceSubtypeQuestion.is_active == True,
        )
        .order_by(ServiceSubtypeQuestion.position, ServiceSubtypeQuestion.question_id)
    ).all()
