import json
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.models import Transport, Customer


router = APIRouter(
    prefix="/validation",
    tags=["Transport Validation"],
)


ALLOWED_CATEGORIES = {
    "TOURNEE",
    "EXPRESS",
    "HORS_TOURNEE",
}

CANCELLED_STATUSES = {
    "cancelled",
    "canceled",
    "annule",
    "annulé",
    "annulee",
    "annulée",
    "cancelado",
}


class TransportCorrection(BaseModel):
    transport_date: Optional[date] = None
    amount_ht: Optional[Decimal] = Field(default=None, ge=0)
    customer_id: Optional[int] = Field(default=None, gt=0)
    category: Optional[str] = None

    class Config:
        extra = "forbid"


def is_cancelled(transport: Transport) -> bool:
    status = (transport.status or "").strip().casefold()
    return status in CANCELLED_STATUSES


def get_validation_errors(
    transport: Transport,
    db: Session,
) -> list[str]:
    errors = []

    if is_cancelled(transport):
        errors.append("Cancelled transports cannot be approved.")
        return errors

    if transport.transport_date is None:
        errors.append(
            "Missing requested delivery date (Date de livraison demandée)."
        )

    if transport.amount_ht is None:
        errors.append(
            "Missing invoiced price (Prix facturé)."
        )
    else:
        try:
            amount = Decimal(str(transport.amount_ht))
            if not amount.is_finite() or amount < 0:
                errors.append("The invoiced price is invalid.")
        except Exception:
            errors.append("The invoiced price is invalid.")

    if not transport.category:
        errors.append("Transport category is missing.")
    elif transport.category.strip().upper() not in ALLOWED_CATEGORIES:
        errors.append("Transport category is not valid.")

    if transport.customer_id is None:
        errors.append("Customer is missing.")
    else:
        customer = db.query(Customer).filter(
            Customer.id == transport.customer_id
        ).first()

        if customer is None:
            errors.append("Assigned customer does not exist.")
        elif not customer.is_active:
            errors.append("Assigned customer is inactive.")

    return errors


def save_errors(transport: Transport, errors: list[str]):
    transport.validation_errors = json.dumps(
        errors,
        ensure_ascii=False,
    )


def transport_response(transport: Transport, db: Session):
    customer = None

    if transport.customer_id is not None:
        customer = db.query(Customer).filter(
            Customer.id == transport.customer_id
        ).first()

    try:
        stored_errors = json.loads(transport.validation_errors or "[]")
        if not isinstance(stored_errors, list):
            stored_errors = []
    except (ValueError, TypeError):
        stored_errors = []

    current_errors = get_validation_errors(transport, db)

    return {
        "id": transport.id,
        "reference": transport.reference,
        "transport_date": (
            transport.transport_date.isoformat()
            if transport.transport_date
            else None
        ),
        "amount_ht": (
            str(transport.amount_ht)
            if transport.amount_ht is not None
            else None
        ),
        "category": transport.category,
        "customer_id": transport.customer_id,
        "customer_name": customer.name if customer else None,
        "group_id": customer.group_id if customer else None,
        "group_name": (
            customer.group.name
            if customer and customer.group
            else None
        ),
        "source_status": transport.status,
        "cancelled": is_cancelled(transport),
        "needs_review": transport.needs_review,
        "validation_errors": stored_errors,
        "current_validation_errors": current_errors,
        "approved": (
            not transport.needs_review
            and not current_errors
            and not is_cancelled(transport)
        ),
    }


@router.get("/review")
def list_transports_for_review(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(Transport).options(
        joinedload(Transport.customer).joinedload(Customer.group)
    ).filter(
        Transport.needs_review.is_(True)
    ).order_by(Transport.id.asc())

    total = query.count()
    transports = query.offset(offset).limit(limit).all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "transports": [
            transport_response(transport, db)
            for transport in transports
        ],
    }


@router.get("/transports/{transport_id}")
def get_transport_for_review(
    transport_id: int,
    db: Session = Depends(get_db),
):
    transport = db.query(Transport).options(
        joinedload(Transport.customer).joinedload(Customer.group)
    ).filter(
        Transport.id == transport_id
    ).first()

    if transport is None:
        raise HTTPException(
            status_code=404,
            detail="Transport not found.",
        )

    return transport_response(transport, db)


@router.patch("/transports/{transport_id}")
def correct_transport(
    transport_id: int,
    correction: TransportCorrection,
    db: Session = Depends(get_db),
):
    transport = db.query(Transport).filter(
        Transport.id == transport_id
    ).first()

    if transport is None:
        raise HTTPException(
            status_code=404,
            detail="Transport not found.",
        )

    if is_cancelled(transport):
        raise HTTPException(
            status_code=409,
            detail="Cancelled transports cannot be corrected for approval.",
        )

    changes = correction.dict(exclude_unset=True)

    if "category" in changes and changes["category"] is not None:
        category = changes["category"].strip().upper()

        if category not in ALLOWED_CATEGORIES:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Invalid category. Use TOURNEE, EXPRESS "
                    "or HORS_TOURNEE."
                ),
            )

        changes["category"] = category

    if "customer_id" in changes and changes["customer_id"] is not None:
        customer = db.query(Customer).filter(
            Customer.id == changes["customer_id"]
        ).first()

        if customer is None:
            raise HTTPException(
                status_code=404,
                detail="Customer not found.",
            )

        if not customer.is_active:
            raise HTTPException(
                status_code=409,
                detail="Cannot assign an inactive customer.",
            )

    for field, value in changes.items():
        setattr(transport, field, value)

    # A correction always requires explicit approval afterwards.
    transport.needs_review = True

    errors = get_validation_errors(transport, db)
    save_errors(transport, errors)

    db.commit()
    db.refresh(transport)

    return {
        "message": "Transport corrected. Approval is still required.",
        "transport": transport_response(transport, db),
    }


@router.post("/transports/{transport_id}/approve")
def approve_transport(
    transport_id: int,
    db: Session = Depends(get_db),
):
    transport = db.query(Transport).filter(
        Transport.id == transport_id
    ).first()

    if transport is None:
        raise HTTPException(
            status_code=404,
            detail="Transport not found.",
        )

    errors = get_validation_errors(transport, db)

    if errors:
        save_errors(transport, errors)
        transport.needs_review = True
        db.commit()

        raise HTTPException(
            status_code=409,
            detail={
                "message": "Transport cannot be approved.",
                "errors": errors,
            },
        )

    transport.needs_review = False
    save_errors(transport, [])

    db.commit()
    db.refresh(transport)

    return {
        "message": "Transport approved successfully.",
        "transport": transport_response(transport, db),
    }


@router.post("/transports/{transport_id}/reopen")
def reopen_transport(
    transport_id: int,
    db: Session = Depends(get_db),
):
    transport = db.query(Transport).filter(
        Transport.id == transport_id
    ).first()

    if transport is None:
        raise HTTPException(
            status_code=404,
            detail="Transport not found.",
        )

    transport.needs_review = True

    errors = get_validation_errors(transport, db)
    save_errors(transport, errors)

    db.commit()
    db.refresh(transport)

    return {
        "message": "Transport returned to manual review.",
        "transport": transport_response(transport, db),
    }
