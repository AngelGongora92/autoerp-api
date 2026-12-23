import re
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import select, func, or_
from typing import List, Optional

# Importar las clases de Pydantic desde su nuevo archivo
from .schemas.user import (
    CustomerResponse,
    CustomerSearchResponse,
    CustomerUpdate,
    CustomerCreate,
    ContactResponse
)

# Reutilizamos la dependencia get_db y los modelos
from .database import User, Permission, Customer, get_db, Contact
from api.auth_deps import get_current_user


# --- Creación del Router ---
router = APIRouter()

@router.get("/", response_model=List[CustomerResponse])
async def get_all_customers(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Obtiene una lista de todos los clientes.
    """
    stmt = select(Customer).where(Customer.company_id == current_user.company_id)
    customers = db.scalars(stmt).unique().all()
    return customers


@router.get("/search", response_model=List[CustomerSearchResponse])
async def search_customers(
    q: Optional[str] = None,
    full_name: Optional[str] = None,
    name: Optional[str] = None,
    phone: Optional[str] = None,
    email: Optional[str] = None,
    limit: int = 10,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Busca clientes por nombre completo (fname, lname), nombre de compañía (cname),
    correo electrónico o número de teléfono (Customer.phone o Contact.phone).
    Soporta búsqueda combinada o específica mediante `q`, `full_name`, `name`, `phone` y `email`. (AUT-228, AUT-242, AUT-252)
    """
    conditions = []

    # 1. Búsqueda por término de texto o nombre
    name_term_str = (name or full_name or q or "").strip()
    if name_term_str and len(name_term_str) >= 2:
        search_term = f"%{name_term_str.lower()}%"
        full_name_db = func.concat(Customer.fname, ' ', Customer.lname)
        conditions.extend([
            full_name_db.ilike(search_term),
            Customer.cname.ilike(search_term),
            Customer.fname.ilike(search_term),
            Customer.lname.ilike(search_term),
            Customer.email.ilike(search_term),
            Customer.contacts.any(func.concat(Contact.fname, ' ', Contact.lname).ilike(search_term)),
        ])

    # 2. Búsqueda numérica flexible en teléfonos
    phone_input = (phone or (q if not name else "") or "").strip()
    clean_digits = re.sub(r"\D", "", phone_input)
    if clean_digits and len(clean_digits) >= 3:
        digits_term = f"%{clean_digits}%"
        clean_cust_phone = func.replace(func.replace(func.replace(func.replace(func.replace(Customer.phone, ' ', ''), '-', ''), '+', ''), '(', ''), ')', '')
        clean_contact_phone = func.replace(func.replace(func.replace(func.replace(func.replace(Contact.phone, ' ', ''), '-', ''), '+', ''), '(', ''), ')', '')

        conditions.extend([
            Customer.phone.ilike(digits_term),
            clean_cust_phone.ilike(digits_term),
            Customer.contacts.any(Contact.phone.ilike(digits_term)),
            Customer.contacts.any(clean_contact_phone.ilike(digits_term)),
        ])
    elif phone_input and len(phone_input) >= 3:
        p_term = f"%{phone_input.lower()}%"
        conditions.extend([
            Customer.phone.ilike(p_term),
            Customer.contacts.any(Contact.phone.ilike(p_term)),
        ])

    # 3. Búsqueda por correo electrónico (AUT-252)
    email_input = (email or "").strip()
    if email_input and len(email_input) >= 3:
        email_term = f"%{email_input.lower()}%"
        conditions.append(Customer.email.ilike(email_term))

    if not conditions:
        return []

    stmt = (
        select(Customer)
        .where(
            Customer.company_id == current_user.company_id,
            or_(*conditions)
        )
        .limit(max(1, min(limit, 50)))
    )

    customers = db.scalars(stmt).unique().all()
    return customers


def _normalize_customer_identity(
    is_company: Optional[bool],
    cname: Optional[str],
    fname: Optional[str],
    lname: Optional[str],
):
    """Normaliza y valida los campos de identidad del cliente según is_company."""
    if bool(is_company):
        clean_cname = (cname or "").strip() or None
        if not clean_cname:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El nombre de la empresa es obligatorio cuando el cliente es empresa.",
            )
        return True, clean_cname, None, None

    clean_fname = (fname or "").strip() or None
    clean_lname = (lname or "").strip() or None
    if not clean_fname or not clean_lname:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El nombre y apellido son obligatorios cuando el cliente es persona física.",
        )
    return False, None, clean_fname, clean_lname


@router.post("/", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
async def create_customer(
    customer_data: CustomerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Crea un nuevo customer en la base de datos.
    """
    # 1. Verificar si el email ya está en uso en esta misma empresa
    existing_customer = db.scalars(
        select(Customer).where(
            Customer.email == customer_data.email, 
            Customer.company_id == current_user.company_id
        )
    ).first()
    if existing_customer:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El email ya está en uso en este taller."
        )

    is_company, clean_cname, clean_fname, clean_lname = _normalize_customer_identity(
        customer_data.is_company,
        customer_data.cname,
        customer_data.fname,
        customer_data.lname,
    )

    # 2. Preparar los datos del nuevo customer
    new_customer = Customer(
        is_company=is_company,
        cname=clean_cname,
        fname=clean_fname,
        lname=clean_lname,
        address1=customer_data.address1,
        address2=customer_data.address2,
        email=customer_data.email,
        phone=customer_data.phone,
        company_id=current_user.company_id
    )

    db.add(new_customer)
    db.commit()
    db.refresh(new_customer)
    return new_customer


@router.get("/{customer_id}", response_model=CustomerResponse)
async def get_customer_by_id(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Obtiene un solo customer por su ID.
    """
    customer = db.scalar(
        select(Customer).where(Customer.customer_id == customer_id, Customer.company_id == current_user.company_id)
    )

    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cliente no encontrado o acceso denegado."
        )
    
    return customer


@router.put("/{customer_id}", response_model=CustomerResponse)
async def update_customer(
    customer_id: int,
    customer_data: CustomerUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Actualiza un customer existente.
    """
    customer = db.scalar(
        select(Customer).where(Customer.customer_id == customer_id, Customer.company_id == current_user.company_id)
    )

    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cliente no encontrado o acceso denegado."
        )
    
    # Convertir el modelo Pydantic a un diccionario, excluyendo campos no enviados
    update_data = customer_data.model_dump(exclude_unset=True)

    if any(k in update_data for k in ("is_company", "cname", "fname", "lname")):
        target_is_company = update_data.get("is_company", customer.is_company)
        target_cname = update_data.get("cname", customer.cname)
        target_fname = update_data.get("fname", customer.fname)
        target_lname = update_data.get("lname", customer.lname)
        is_company, clean_cname, clean_fname, clean_lname = _normalize_customer_identity(
            target_is_company,
            target_cname,
            target_fname,
            target_lname,
        )
        update_data["is_company"] = is_company
        update_data["cname"] = clean_cname
        update_data["fname"] = clean_fname
        update_data["lname"] = clean_lname

    for key, value in update_data.items():
        setattr(customer, key, value)

    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_customer_by_id(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Elimina un usuario de la base de datos por su ID.
    """
    customer = db.scalar(
        select(Customer).where(Customer.customer_id == customer_id, Customer.company_id == current_user.company_id)
    )

    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cliente no encontrado o acceso denegado."
        )

    db.delete(customer)
    db.commit()
    return

@router.get("/{customer_id}/contacts/", response_model=List[ContactResponse])
async def get_contacts_by_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Obtiene todos los contactos asociados a un cliente específico.
    """
    # Verificar si el cliente existe y pertenece a la misma empresa
    customer = db.scalar(
        select(Customer).where(Customer.customer_id == customer_id, Customer.company_id == current_user.company_id)
    )
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cliente no encontrado o acceso denegado."
        )
    
    # Obtener los contactos asociados al cliente
    stmt = select(Contact).where(Contact.customer_id == customer_id)
    contacts = db.scalars(stmt).unique().all()
    
    return contacts