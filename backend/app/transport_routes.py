from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.database import get_db
from app.models.models import Transport, Customer
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.database import get_db
from app.models.models import Transport, Customer
from app.schemas.transport import TransportCreate, TransportRead

router = APIRouter(prefix="/transports", tags=["Transports"])


@router.post("/", response_model=TransportRead, status_code=201)
def create_transport(
    data: TransportCreate,
    db: Session = Depends(get_db),
):
    existing = db.query(Transport).filter(
        Transport.reference == data.reference
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Transport reference already exists",
        )

    customer = db.query(Customer).filter(
        Customer.id == data.customer_id
    ).first()

    if customer is None:
        raise HTTPException(
            status_code=404,
            detail="Customer not found",
        )

    if not customer.is_active:
        raise HTTPException(
            status_code=400,
            detail="Cannot create a transport for an inactive customer",
        )

    transport = Transport(
        reference=data.reference,
        transport_date=data.transport_date,
        description=data.description,
        category=data.category,
        amount_ht=data.amount_ht,
        customer_id=data.customer_id,
    )

    db.add(transport)

    try:
        db.commit()
        db.refresh(transport)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Transport reference already exists",
        )

    return transport


@router.get("/", response_model=list[TransportRead])
def get_transports(
    customer_id: int | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Transport)

    if customer_id is not None:
        query = query.filter(
            Transport.customer_id == customer_id
        )

    return query.order_by(Transport.id).all()


@router.get("/{transport_id}", response_model=TransportRead)
def get_transport(
    transport_id: int,
    db: Session = Depends(get_db),
):
    transport = db.query(Transport).filter(
        Transport.id == transport_id
    ).first()

    if transport is None:
        raise HTTPException(
            status_code=404,
            detail="Transport not found",
        )

    return transport
