from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from sqlalchemy import select, func
import math
from .database import get_db, Order, OrderExtraItems, OrderExtraInfo, BodyworkDetailTypes, BodyworkDetails, OrderInventoryData, User, Vehicle, Model, Customer, Appointment, AppointmentStatus, OrderItem, InventoryTypes, InventoryItems, ServiceReason, ServiceSubtype, ServiceSubtypeQuestion
from sqlalchemy.orm import joinedload, selectinload
from .schemas.user import CreateOrder, OrderResponse, OrderResponseNested, OrderUpdate, OrderExtraItemsResponse, OrderExtraInfoCreate, OrderExtraInfoResponse, BodyworkDetailTypesResponse, BodyworkDetailTypesCreate, BodyworkDetailsResponse, BodyworkDetailsCreate, BodyworkDetailTypesUpdate, BodyworkDetailsUpdate, InventoryTypesResponse, InventoryTypesCreate, InventoryItemsCreate, InventoryItemsResponse, InventoryItemsByTypeResponse, InventoryItemReorder, OrderInventoryDataCreate, OrderInventoryDataResponse, InventoryTypesReorder, InventoryTypesUpdate, InventoryItemsUpdate, OrdersPaginatedResponse, OrderItemCreate, OrderItemResponse
from api.auth_deps import get_current_user

router = APIRouter()



def _build_validated_order_items(
    db: Session,
    order_id: int,
    company_id: int,
    items_input: List[OrderItemCreate],
    default_priority_id: Optional[int] = 2,
) -> List[OrderItem]:
    """Valida motivos y subtipos contra el tenant y construye las instancias OrderItem."""
    if not items_input:
        return []

    reason_ids = list({itm.reason_id for itm in items_input})
    reasons = db.scalars(
        select(ServiceReason).where(
            ServiceReason.reason_id.in_(reason_ids),
            ServiceReason.company_id == company_id,
        )
    ).all()
    reasons_by_id = {r.reason_id: r for r in reasons}
    if len(reasons_by_id) != len(reason_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uno o más motivos seleccionados no pertenecen a la empresa.",
        )

    subtype_ids = list({itm.subtype_id for itm in items_input if itm.subtype_id is not None})
    subtypes_by_id = {}
    questions_by_subtype = {}
    if subtype_ids:
        subtypes = db.scalars(
            select(ServiceSubtype).where(
                ServiceSubtype.subtype_id.in_(subtype_ids),
                ServiceSubtype.company_id == company_id,
            )
        ).all()
        subtypes_by_id = {s.subtype_id: s for s in subtypes}
        all_questions = db.scalars(
            select(ServiceSubtypeQuestion).where(
                ServiceSubtypeQuestion.subtype_id.in_(subtype_ids),
                ServiceSubtypeQuestion.company_id == company_id,
                ServiceSubtypeQuestion.is_active == True,
            )
        ).all()
        for q in all_questions:
            questions_by_subtype.setdefault(q.subtype_id, []).append(q)

    built_items: List[OrderItem] = []
    for itm in items_input:
        reason_obj = reasons_by_id[itm.reason_id]
        if getattr(reason_obj, "require_subtype", False) and itm.subtype_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"El motivo '{reason_obj.reason}' requiere seleccionar un subtipo.",
            )

        if itm.subtype_id is not None:
            st = subtypes_by_id.get(itm.subtype_id)
            if not st or st.reason_id != itm.reason_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="El subtipo seleccionado no corresponde al motivo elegido.",
                )
            if getattr(st, "has_questionnaire", False):
                mandatory_questions = [q for q in questions_by_subtype.get(st.subtype_id, []) if q.is_mandatory]
                if mandatory_questions:
                    answers_map = {
                        a.question_id: a.answer
                        for a in (itm.questionnaire_answers or [])
                        if a.question_id is not None
                    }
                    for mq in mandatory_questions:
                        ans = answers_map.get(mq.question_id)
                        if ans is None or (isinstance(ans, str) and not ans.strip()):
                            raise HTTPException(
                                status_code=status.HTTP_400_BAD_REQUEST,
                                detail=f"La pregunta '{mq.label}' es obligatoria para el subtipo '{st.name}'.",
                            )

        cust_comments = (itm.customer_comments or "").strip() or None
        internal_obs = (itm.internal_observations or "").strip() or None
        q_answers = (
            [a.model_dump() for a in itm.questionnaire_answers]
            if itm.questionnaire_answers
            else None
        )
        built_items.append(
            OrderItem(
                order_id=order_id,
                reason_id=itm.reason_id,
                subtype_id=itm.subtype_id,
                custom_description=None,
                notes=cust_comments,
                customer_comments=cust_comments,
                internal_observations=internal_obs,
                questionnaire_answers=q_answers,
                priority_id=itm.priority_id or default_priority_id or 2,
                quantity=1.0,
                unit_price=0.0,
                is_approved=False,
            )
        )
    return built_items


@router.post("/", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    order_data: CreateOrder,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Crea una nueva orden en la base de datos.
    Si se envían 'items', los valida y persiste en order_items.
    Si no se envían 'items' y se proporciona appointment_id, traslada los items de la cita.
    """
    order_dict = order_data.model_dump()
    items_input_raw = order_dict.pop("items", None)
    appointment_id = order_dict.get("appointment_id")

    appointment = None
    if appointment_id:
        appointment = db.scalar(
            select(Appointment).where(
                Appointment.appointment_id == appointment_id,
                Appointment.company_id == current_user.company_id,
            )
        )
        if not appointment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cita no encontrada o no pertenece a la empresa.",
            )

    new_order = Order(**order_dict)
    new_order.company_id = current_user.company_id

    db.add(new_order)
    db.flush()

    if items_input_raw is not None:
        parsed_items = order_data.items or []
        for oi in _build_validated_order_items(
            db,
            new_order.order_id,
            current_user.company_id,
            parsed_items,
            new_order.priority_id or 2,
        ):
            db.add(oi)

    if appointment:
        # 1. Asegurar status 'atendida'
        attended_status = db.scalar(
            select(AppointmentStatus).where(
                func.lower(AppointmentStatus.status).in_(["atendida", "atendido"])
            )
        )
        if not attended_status:
            attended_status = db.scalar(
                select(AppointmentStatus).where(AppointmentStatus.status_id == 4)
            )
        if not attended_status:
            attended_status = AppointmentStatus(status_id=4, status="atendida")
            db.add(attended_status)
            db.flush()

        appointment.status_id = attended_status.status_id
        appointment.order_id = new_order.order_id

        # Si la cita era temporal, asegurar que se sincronicen customer_id y vehicle_id
        if not appointment.customer_id and new_order.customer_id:
            appointment.customer_id = new_order.customer_id
        if not appointment.vehicle_id and new_order.vehicle_id:
            appointment.vehicle_id = new_order.vehicle_id

        # 2. Copiar items de la cita a order_items solo si el frontend no envió items explícitos
        if items_input_raw is None and appointment.items:
            for item in appointment.items:
                order_item = OrderItem(
                    order_id=new_order.order_id,
                    reason_id=item.reason_id,
                    subtype_id=None,
                    custom_description=None,
                    notes=item.notes,
                    customer_comments=item.notes,
                    priority_id=new_order.priority_id or 2,
                    quantity=1.0,
                    unit_price=0.0,
                    is_approved=False,
                )
                db.add(order_item)

    db.commit()
    db.refresh(new_order)

    return new_order


@router.put("/{order_id}/items", response_model=List[OrderItemResponse])
async def sync_order_items(
    order_id: int,
    items: List[OrderItemCreate],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Reemplaza/sincroniza los motivos de servicio (order_items) de una orden existente.
    """
    order = db.scalar(
        select(Order).where(
            Order.order_id == order_id,
            Order.company_id == current_user.company_id,
        )
    )
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orden no encontrada o acceso denegado.",
        )

    built_items = _build_validated_order_items(
        db,
        order_id,
        current_user.company_id,
        items,
        order.priority_id or 2,
    )
    db.query(OrderItem).filter(OrderItem.order_id == order_id).delete()
    for oi in built_items:
        db.add(oi)
    db.commit()

    return db.scalars(
        select(OrderItem)
        .options(
            joinedload(OrderItem.reason),
            joinedload(OrderItem.subtype),
            joinedload(OrderItem.priority),
        )
        .where(OrderItem.order_id == order_id)
        .order_by(OrderItem.order_item_id)
    ).all()

@router.patch("/{order_id}", response_model=OrderResponse)
async def update_order(
    order_id: int,
    order_data: OrderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Actualiza una orden existente de forma parcial.
    """
    order = db.scalar(
        select(Order).where(Order.order_id == order_id, Order.company_id == current_user.company_id)
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found or access denied")

    # Convierte el modelo Pydantic a un diccionario, excluyendo campos no enviados
    update_data = order_data.model_dump(exclude_unset=True)

    # Actualiza los campos del objeto de la base de datos
    for key, value in update_data.items():
        setattr(order, key, value)

    db.commit()
    db.refresh(order)

    return order


@router.get("/", response_model=OrdersPaginatedResponse)
async def get_all_orders(
    page: int = 1,
    limit: int = 20,
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Obtiene una lista paginada de todas las órdenes con sus relaciones anidadas, permitiendo búsqueda y filtrado.
    """
    count_stmt = select(func.count()).select_from(Order).where(Order.company_id == current_user.company_id)
    stmt = (
        select(Order)
        .where(Order.company_id == current_user.company_id)
        .options(
            joinedload(Order.customer),
            joinedload(Order.vehicle).joinedload(Vehicle.model).joinedload(Model.make),
            joinedload(Order.mechanic),
            joinedload(Order.advisor)
        )
    )

    if status_filter and status_filter != "all":
        try:
            op_status_id = int(status_filter)
            count_stmt = count_stmt.where(Order.op_status_id == op_status_id)
            stmt = stmt.where(Order.op_status_id == op_status_id)
        except ValueError:
            pass

    if search:
        search_term = f"%{search}%"
        count_stmt = count_stmt.join(Order.customer, isouter=True).join(Order.vehicle, isouter=True)
        stmt = stmt.join(Order.customer, isouter=True).join(Order.vehicle, isouter=True)
        
        filter_cond = (
            Order.c_order_id.ilike(search_term) |
            Customer.fname.ilike(search_term) |
            Customer.lname.ilike(search_term) |
            Customer.cname.ilike(search_term) |
            Vehicle.plate.ilike(search_term)
        )
        count_stmt = count_stmt.where(filter_cond)
        stmt = stmt.where(filter_cond)

    pending_count = db.scalar(
        select(func.count()).select_from(Order).where(Order.company_id == current_user.company_id, Order.op_status_id == 1)
    ) or 0
    in_progress_count = db.scalar(
        select(func.count()).select_from(Order).where(Order.company_id == current_user.company_id, Order.op_status_id == 2)
    ) or 0
    completed_count = db.scalar(
        select(func.count()).select_from(Order).where(Order.company_id == current_user.company_id, Order.op_status_id == 3)
    ) or 0

    total = db.scalar(count_stmt) or 0
    stmt = stmt.order_by(Order.order_date.desc()).offset((page - 1) * limit).limit(limit)
    orders = db.scalars(stmt).unique().all()
    pages = math.ceil(total / limit) if limit > 0 else 1

    return {
        "orders": orders,
        "total": total,
        "page": page,
        "limit": limit,
        "pages": pages,
        "pending_count": pending_count,
        "in_progress_count": in_progress_count,
        "completed_count": completed_count
    }


@router.get("/{order_id}", response_model=OrderResponseNested)
async def get_order_by_id(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Obtiene orden por ID incluyendo relaciones anidadas (customer, vehicle, advisor, mechanic, items).
    """
    stmt = (
        select(Order)
        .options(
            joinedload(Order.customer),
            joinedload(Order.vehicle).joinedload(Vehicle.model).joinedload(Model.make),
            joinedload(Order.vehicle).joinedload(Vehicle.motor),
            joinedload(Order.advisor),
            joinedload(Order.mechanic),
            selectinload(Order.items).joinedload(OrderItem.reason),
            selectinload(Order.items).joinedload(OrderItem.subtype),
            selectinload(Order.items).joinedload(OrderItem.priority),
        )
        .where(Order.order_id == order_id, Order.company_id == current_user.company_id)
    )
    order = db.scalar(stmt)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found or access denied")
    return order


@router.get("/customId/{c_order_id}", response_model=OrderResponse)
async def get_order_by_custom_id(
    c_order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Obtiene orden por el custom_ID
    """
    stmt = select(Order).where(Order.c_order_id == c_order_id, Order.company_id == current_user.company_id)
    order = db.scalars(stmt).first()
    if not order:
        raise HTTPException(status_code=404, detail=f"Order with custom ID '{c_order_id}' not found or access denied")
    return order

@router.get("/extra-items/", response_model=List[OrderExtraItemsResponse])
async def get_all_order_extra_items(
    db: Session = Depends(get_db),
):
    """
    Obtiene todos los ítems extra de órdenes.
    """
    stmt = select(OrderExtraItems)
    items = db.scalars(stmt).all()
    return items

@router.get("/extra-info/{order_id}", response_model=List[OrderExtraInfoResponse])
async def get_order_extra_info(
    order_id: int,
    db: Session = Depends(get_db),
):
    """
    Obtiene toda la información extra asociada a una orden específica.
    """
    stmt = select(OrderExtraInfo).where(OrderExtraInfo.order_id == order_id)
    extra_info = db.scalars(stmt).all()
    return extra_info

@router.post("/extra-info/", response_model=List[OrderExtraInfoResponse], status_code=status.HTTP_200_OK,
             summary="Crea o actualiza entradas de información extra para una orden (Upsert)")
async def upsert_order_extra_info(
    order_extra_info: List[OrderExtraInfoCreate],
    db: Session = Depends(get_db),
):
    """
    Crea o actualiza (Upsert) una o más entradas de información extra asociadas a una orden.
    Acepta una lista de objetos. Para cada objeto:
    - Si la combinación `(order_id, item_id)` ya existe, actualiza el campo `info`.
    - Si no existe, crea una nueva entrada.
    """
    processed_info = []
    for info_data in order_extra_info:
        # 1. Buscar si la entrada ya existe usando la clave primaria compuesta
        existing_info = db.get(OrderExtraInfo, (info_data.order_id, info_data.item_id))
 
        if existing_info:
            # 2. Si existe, actualiza el campo 'info'
            existing_info.info = info_data.info
            db.add(existing_info) # Marcar el objeto como 'dirty' para que se guarde
            processed_info.append(existing_info)
        else:
            # 3. Si no existe, crea una nueva entrada
            # (Opcional pero recomendado) Verificar que las FKs existan
            if not db.get(Order, info_data.order_id):
                raise HTTPException(status_code=404, detail=f"Order with ID {info_data.order_id} not found.")
            if not db.get(OrderExtraItems, info_data.item_id):
                raise HTTPException(status_code=404, detail=f"Item with ID {info_data.item_id} not found.")
 
            new_info = OrderExtraInfo(**info_data.model_dump())
            db.add(new_info)
            processed_info.append(new_info)
 
    db.commit()
 
    # Refrescar cada objeto para obtener el estado final de la DB (útil si hay triggers o defaults)
    for info in processed_info:
        db.refresh(info)
 
    return processed_info


@router.get("/bodywork-detail-types/", response_model=List[BodyworkDetailTypesResponse])
async def get_all_bodywork_detail_types(
    db: Session = Depends(get_db),
):
    """
    Obtiene todos los tipos de detalle de carrocería.
    """
    stmt = select(BodyworkDetailTypes)
    detail_types = db.scalars(stmt).all()
    return detail_types

@router.post("/bodywork-detail-types/", response_model=BodyworkDetailTypesResponse, status_code=status.HTTP_201_CREATED)
async def create_bodywork_detail_type(
    detail_type_data: BodyworkDetailTypesCreate,
    db: Session = Depends(get_db),
):
    """
    Crea un nuevo tipo de detalle de carrocería.
    """
    new_detail_type = BodyworkDetailTypes(**detail_type_data.model_dump())
    db.add(new_detail_type)
    db.commit()
    db.refresh(new_detail_type)
    return new_detail_type

@router.patch("/bodywork-detail-types/{detail_type_id}", response_model=BodyworkDetailTypesResponse)
async def update_bodywork_detail_type(
    detail_type_id: int,
    detail_type_data: BodyworkDetailTypesUpdate,
    db: Session = Depends(get_db),
):
    """
    Actualiza parcialmente un tipo de detalle de carrocería existente.
    """
    detail_type = db.get(BodyworkDetailTypes, detail_type_id)
    if not detail_type:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bodywork Detail Type with ID {detail_type_id} not found."
        )

    # Actualiza los campos
    update_data = detail_type_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(detail_type, key, value)

    db.commit()
    db.refresh(detail_type)
    return detail_type

@router.get("/bodywork-details/{order_id}", response_model=List[BodyworkDetailsResponse])
async def get_bodywork_details(
    order_id: int,
    db: Session = Depends(get_db),
):
    """
    Obtiene todos los detalles de la lista de verificación de carrocería para una orden.
    """
    stmt = select(BodyworkDetails).where(BodyworkDetails.order_id == order_id)
    details = db.scalars(stmt).all()
    return details

@router.patch("/bodywork-details/{detail_id}", response_model=BodyworkDetailsResponse)
async def update_bodywork_detail(
    detail_id: int,
    detail_data: BodyworkDetailsUpdate,
    db: Session = Depends(get_db),
):
    """
    Actualiza parcialmente un detalle de la lista de verificación de carrocería.
    """
    detail = db.get(BodyworkDetails, detail_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bodywork Detail with ID {detail_id} not found."
        )

    # Actualiza los campos
    update_data = detail_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(detail, key, value)

    db.commit()
    db.refresh(detail)
    return detail

@router.delete("/bodywork-details/{detail_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bodywork_detail(
    detail_id: int,
    db: Session = Depends(get_db),
):
    """
    Elimina un detalle específico de la lista de verificación de carrocería.
    """
    detail = db.get(BodyworkDetails, detail_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bodywork Detail with ID {detail_id} not found."
        )

    db.delete(detail)
    db.commit()
    return None


@router.post("/bodywork-details/", response_model=List[BodyworkDetailsResponse], status_code=status.HTTP_201_CREATED)
async def create_bodywork_details(
    detail_items: List[BodyworkDetailsCreate],
    db: Session = Depends(get_db),
):
    """
    Crea una o más entradas en la lista de verificación de carrocería para una orden.
    Acepta una lista de objetos de checklist.
    """
    created_items = []
    for item_data in detail_items:
        # (Opcional pero recomendado) Verificar que las FKs existan para cada item
        if not db.get(Order, item_data.order_id):
            raise HTTPException(status_code=404, detail=f"Order with ID {item_data.order_id} not found.")
        if not db.get(BodyworkDetailTypes, item_data.detail_type_id):
            raise HTTPException(status_code=404, detail=f"Bodywork Detail Type with ID {item_data.detail_type_id} not found.")

        new_item = BodyworkDetails(**item_data.model_dump())
        db.add(new_item)
        created_items.append(new_item)

    db.commit()

    # Refrescar cada objeto para obtener los IDs generados por la base de datos
    for item in created_items:
        db.refresh(item)

    return created_items

@router.get("/order-exists/{c_order_id}", response_model=bool)
async def check_order_exists(
    c_order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Verifica si una orden existe.
    """
    order = db.scalar(
        select(Order).where(Order.c_order_id == c_order_id, Order.company_id == current_user.company_id)
    )
    return order is not None

@router.get("/last-order-id/", response_model=Optional[str])
async def get_last_order_id(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Obtiene el ID de la última orden.
    """
    stmt = select(Order).where(Order.company_id == current_user.company_id).order_by(Order.order_id.desc())
    last_order = db.scalars(stmt).first()
    if last_order:
        return last_order.c_order_id
    return None

@router.post("/inventory-types/", response_model=InventoryTypesResponse, status_code=status.HTTP_201_CREATED)
async def create_inventory_type(
    inventory_type: InventoryTypesCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Crea un nuevo tipo de inventario para la empresa actual. La posición se asigna automáticamente.
    """
    # Calcular la siguiente posición
    max_position_stmt = select(func.max(InventoryTypes.position)).where(
        InventoryTypes.company_id == current_user.company_id
    )
    max_position = db.scalar(max_position_stmt)
    next_position = (max_position + 1) if max_position is not None else 0

    new_inventory_type = InventoryTypes(
        **inventory_type.model_dump(),
        position=next_position,
        company_id=current_user.company_id
    )
    db.add(new_inventory_type)
    db.commit()
    db.refresh(new_inventory_type)
    return new_inventory_type

@router.get("/inventory-types/", response_model=List[InventoryTypesResponse])
async def get_all_inventory_types(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Obtiene todos los tipos de inventario de la empresa actual.
    """
    stmt = select(InventoryTypes).where(
        InventoryTypes.company_id == current_user.company_id
    ).order_by(InventoryTypes.position)
    inventory_types = db.scalars(stmt).all()
    return inventory_types

@router.patch("/inventory-types/{inv_type_id}", response_model=InventoryTypesResponse)
async def update_inventory_type(
    inv_type_id: int,
    inventory_type_data: InventoryTypesUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Actualiza parcialmente un tipo de inventario existente.
    """
    inventory_type = db.scalar(
        select(InventoryTypes).where(
            InventoryTypes.inv_type_id == inv_type_id,
            InventoryTypes.company_id == current_user.company_id
        )
    )
    if not inventory_type:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory type not found")

    update_data = inventory_type_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(inventory_type, key, value)

    db.commit()
    db.refresh(inventory_type)
    return inventory_type

@router.delete("/inventory-types/{inv_type_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_inventory_type(
    inv_type_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Elimina un tipo de inventario y sus ítems asociados si pertenecen a la empresa actual.
    """
    inventory_type = db.scalar(
        select(InventoryTypes).where(
            InventoryTypes.inv_type_id == inv_type_id,
            InventoryTypes.company_id == current_user.company_id
        )
    )
    if not inventory_type:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory type not found")

    db.delete(inventory_type)
    db.commit()
    return

@router.put("/inventory-types/reorder", status_code=status.HTTP_200_OK)
async def reorder_inventory_types(
    reorder_data: List[InventoryTypesReorder],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Reordena una lista de tipos de inventario de la empresa actual.
    """
    if not reorder_data:
        return {"message": "No inventory types to reorder."}

    position_map = {item.inv_type_id: item.position for item in reorder_data}
    inv_type_ids = list(position_map.keys())

    try:
        types_to_update = db.scalars(
            select(InventoryTypes).where(
                InventoryTypes.inv_type_id.in_(inv_type_ids),
                InventoryTypes.company_id == current_user.company_id
            )
        ).all()

        for inv_type in types_to_update:
            inv_type.position = position_map[inv_type.inv_type_id]
        
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to reorder inventory types: {e}")

    return {"message": "Inventory types reordered successfully."}

@router.post("/inventory-items/", response_model=InventoryItemsResponse, status_code=status.HTTP_201_CREATED)
async def create_inventory_item(
    inventory_item: InventoryItemsCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Crea un nuevo ítem de inventario para la empresa actual.
    """
    # Validar que el tipo de inventario pertenece a la empresa actual
    inv_type = db.scalar(
        select(InventoryTypes).where(
            InventoryTypes.inv_type_id == inventory_item.inv_type_id,
            InventoryTypes.company_id == current_user.company_id
        )
    )
    if not inv_type:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory type not found")

    max_position_stmt = select(func.max(InventoryItems.position)).where(
        InventoryItems.inv_type_id == inventory_item.inv_type_id,
        InventoryItems.company_id == current_user.company_id
    )
    max_position = db.scalar(max_position_stmt)
    next_position = (max_position + 1) if max_position is not None else 0

    new_inventory_item = InventoryItems(
        **inventory_item.model_dump(exclude_defaults=True),
        position=next_position,
        company_id=current_user.company_id
    )
    db.add(new_inventory_item)
    db.commit()
    db.refresh(new_inventory_item)
    return new_inventory_item

@router.get("/inventory-items/{inv_type_id}", response_model=InventoryItemsByTypeResponse)
async def get_inventory_items_by_type(
    inv_type_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Obtiene un tipo de inventario y todos sus ítems asociados de la empresa actual.
    """
    inventory_type = db.scalar(
        select(InventoryTypes).where(
            InventoryTypes.inv_type_id == inv_type_id,
            InventoryTypes.company_id == current_user.company_id
        )
    )
    if not inventory_type:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory type not found")

    stmt = select(InventoryItems).where(
        InventoryItems.inv_type_id == inv_type_id,
        InventoryItems.company_id == current_user.company_id
    ).order_by(InventoryItems.position)
    items = db.scalars(stmt).all()

    return {"inventory_type": inventory_type, "items": items}

@router.delete("/inventory-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_inventory_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Elimina un ítem de inventario si pertenece a la empresa actual.
    """
    item = db.scalar(
        select(InventoryItems).where(
            InventoryItems.item_id == item_id,
            InventoryItems.company_id == current_user.company_id
        )
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory item not found")

    db.delete(item)
    db.commit()
    return

@router.put("/inventory-items/reorder", status_code=status.HTTP_200_OK)
async def reorder_inventory_items(
    reorder_data: List[InventoryItemReorder],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Reordena una lista de ítems de inventario de la empresa actual.
    """
    if not reorder_data:
        return {"message": "No items to reorder."}

    position_map = {item.item_id: item.position for item in reorder_data}
    item_ids = list(position_map.keys())

    try:
        items_to_update = db.scalars(
            select(InventoryItems).where(
                InventoryItems.item_id.in_(item_ids),
                InventoryItems.company_id == current_user.company_id
            )
        ).all()

        for item in items_to_update:
            item.position = position_map[item.item_id]
        
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to reorder items: {e}")

    return {"message": "Items reordered successfully."}

@router.patch("/inventory-items/", response_model=List[InventoryItemsResponse])
async def update_inventory_items(
    items_to_update_data: List[InventoryItemsUpdate],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Actualiza parcialmente múltiples ítems de inventario en una sola operación para la empresa actual.
    """
    if not items_to_update_data:
        return []

    item_ids = [item.item_id for item in items_to_update_data]
    update_data_map = {item.item_id: item.model_dump(exclude_unset=True) for item in items_to_update_data}

    try:
        items_in_db = db.scalars(
            select(InventoryItems).where(
                InventoryItems.item_id.in_(item_ids),
                InventoryItems.company_id == current_user.company_id
            )
        ).all()

        if len(items_in_db) != len(item_ids):
            found_ids = {item.item_id for item in items_in_db}
            missing_ids = set(item_ids) - found_ids
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No se encontraron los siguientes ítems o acceso denegado: {list(missing_ids)}"
            )

        for item in items_in_db:
            item_data = update_data_map[item.item_id]
            for key, value in item_data.items():
                if key != "item_id":
                    setattr(item, key, value)
        
        db.commit()
        
        for item in items_in_db:
            db.refresh(item)
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error al actualizar los ítems: {e}")

    return items_in_db


@router.post("/inventory-data/", response_model=List[OrderInventoryDataResponse], status_code=status.HTTP_200_OK)
async def upsert_order_inventory_data(
    data_entries: List[OrderInventoryDataCreate],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Crea o actualiza (Upsert) múltiples entradas de datos de inventario para una orden de la empresa actual.
    """
    if not data_entries:
        return []

    order_id = data_entries[0].order_id
    
    # Validar que la orden pertenece a la empresa actual
    order = db.scalar(
        select(Order).where(Order.order_id == order_id, Order.company_id == current_user.company_id)
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Orden no encontrada o acceso denegado.")

    processed_entries = []
    item_ids = [entry.item_id for entry in data_entries]

    existing_entries_stmt = select(OrderInventoryData).where(
        OrderInventoryData.order_id == order_id,
        OrderInventoryData.item_id.in_(item_ids)
    )
    existing_entries_map = {entry.item_id: entry for entry in db.scalars(existing_entries_stmt).all()}

    for entry_data in data_entries:
        # Validar que el item de inventario pertenece a la misma empresa
        item = db.scalar(
            select(InventoryItems).where(
                InventoryItems.item_id == entry_data.item_id,
                InventoryItems.company_id == current_user.company_id
            )
        )
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Ítem de inventario {entry_data.item_id} no encontrado o acceso denegado.")

        existing_entry = existing_entries_map.get(entry_data.item_id)
        if existing_entry:
            existing_entry.data = entry_data.data
            processed_entries.append(existing_entry)
        else:
            new_entry = OrderInventoryData(**entry_data.model_dump())
            db.add(new_entry)
            processed_entries.append(new_entry)

    db.commit()
    
    for entry in processed_entries:
        db.refresh(entry)

    return processed_entries

@router.get("/inventory-data/{order_id}/{inv_type_id}", response_model=List[OrderInventoryDataResponse])
async def get_order_inventory_data(
    order_id: int,
    inv_type_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Obtiene todas las entradas de datos de inventario para una orden y tipo de inventario específicos de la empresa actual.
    """
    # Validar que la orden pertenece a la empresa actual
    order = db.scalar(
        select(Order).where(Order.order_id == order_id, Order.company_id == current_user.company_id)
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Orden no encontrada o acceso denegado.")

    # Obtener los item_ids que pertenecen al inv_type_id y a la empresa actual
    item_ids_stmt = select(InventoryItems.item_id).where(
        InventoryItems.inv_type_id == inv_type_id,
        InventoryItems.company_id == current_user.company_id
    )
    item_ids = db.scalars(item_ids_stmt).all()
    if not item_ids:
        return []

    stmt = select(OrderInventoryData).where(
        OrderInventoryData.order_id == order_id,
        OrderInventoryData.item_id.in_(item_ids)
    )
    data_entries = db.scalars(stmt).all()
    return data_entries