import asyncio
from fastapi import HTTPException

from api.database import SessionLocal, Customer, User
from api.customers import create_customer, update_customer
from api.schemas.user import CustomerCreate, CustomerUpdate


async def run_tests():
    db = SessionLocal()
    created_customer_ids = []
    try:
        user = db.query(User).filter(User.is_active == True).first()
        assert user is not None, "Se requiere al menos un usuario activo en BD local"

        # 1. Crear cliente persona física con cname residual -> debe limpiarse a None
        person = await create_customer(
            CustomerCreate(
                is_company=False,
                cname="Empresa Residual Que No Debe Guardarse",
                fname="Carlos",
                lname="Pérez",
                email="aut266_person@test.local",
                phone="5551112233",
            ),
            db=db,
            current_user=user,
        )
        created_customer_ids.append(person.customer_id)
        assert person.is_company is False
        assert person.cname is None, f"Esperado cname=None, obtenido {person.cname}"
        assert person.fname == "Carlos" and person.lname == "Pérez"

        # 2. Crear cliente empresa con fname/lname residuales -> debe limpiar fname/lname
        company_cust = await create_customer(
            CustomerCreate(
                is_company=True,
                cname="Servicios Automotrices S.A.",
                fname="Residual",
                lname="Nombre",
                email="aut266_company@test.local",
                phone="5554445566",
            ),
            db=db,
            current_user=user,
        )
        created_customer_ids.append(company_cust.customer_id)
        assert company_cust.is_company is True
        assert company_cust.cname == "Servicios Automotrices S.A."
        assert company_cust.fname is None and company_cust.lname is None

        # 3. Actualizar persona física a empresa sin cname debe fallar (400)
        try:
            await update_customer(
                person.customer_id,
                CustomerUpdate(is_company=True, cname="   "),
                db=db,
                current_user=user,
            )
            assert False, "Debió fallar al cambiar a empresa sin cname"
        except HTTPException as exc:
            assert exc.status_code == 400

        # 4. Actualizar persona física enviando cname -> debe seguir cname=None
        updated = await update_customer(
            person.customer_id,
            CustomerUpdate(cname="No debe guardarse", fname="Carlos Alberto"),
            db=db,
            current_user=user,
        )
        assert updated.cname is None
        assert updated.fname == "Carlos Alberto"

        print("ALL AUT-266 BACKEND TESTS PASSED!")
    finally:
        for cid in created_customer_ids:
            c = db.query(Customer).filter(Customer.customer_id == cid).first()
            if c:
                db.delete(c)
        db.commit()
        db.close()


if __name__ == "__main__":
    asyncio.run(run_tests())
