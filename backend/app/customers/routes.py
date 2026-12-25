from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.database import get_db
from app.models.models import Customer
from app.schemas.customer import CustomerCreate, CustomerRead

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.post("/", response_model=CustomerRead, status_code=201)
def create_customer(
    customer_data: CustomerCreate,
    db: Session = Depends(get_db),
):
    if customer_data.code:
        existing = db.query(Customer).filter(
            Customer.code == customer_data.code
        ).first()

        if existing:
            raise HTTPException(
                status_code=409,
                detail="Customer code already exists",
            )

    customer = Customer(
        name=customer_data.name,
        code=customer_data.code,
        email=customer_data.email,
    )

    db.add(customer)

    try:
        db.commit()
        db.refresh(customer)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Customer code already exists",
        )

    return customer


@router.get("/", response_model=list[CustomerRead])
def get_customers(db: Session = Depends(get_db)):
    return db.query(Customer).order_by(Customer.id).all()


@router.get("/{customer_id}", response_model=CustomerRead)
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(
        Customer.id == customer_id
    ).first()

    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    return customer


@router.put("/{customer_id}", response_model=CustomerRead)
def update_customer(
    customer_id: int,
    customer_data: CustomerCreate,
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(
        Customer.id == customer_id
    ).first()

    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    if customer_data.code:
        duplicate = db.query(Customer).filter(
            Customer.code == customer_data.code,
            Customer.id != customer_id,
        ).first()

        if duplicate:
            raise HTTPException(
                status_code=409,
                detail="Customer code already exists",
            )

    customer.name = customer_data.name
    customer.code = customer_data.code
    customer.email = customer_data.email

    try:
        db.commit()
        db.refresh(customer)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Customer code already exists",
        )

    return customer


@router.patch("/{customer_id}/deactivate", response_model=CustomerRead)
def deactivate_customer(
    customer_id: int,
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(
        Customer.id == customer_id
    ).first()

    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    customer.is_active = False
    db.commit()
    db.refresh(customer)

    return customer
