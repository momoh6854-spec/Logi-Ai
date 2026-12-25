
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.database import get_db
from app.models.models import Customer, CustomerGroup
from app.schemas.customer_group import (
    CustomerGroupCreate,
    CustomerGroupRead,
    CustomerGroupDetail,
)

router = APIRouter(prefix="/groups", tags=["Customer Groups"])


@router.post("/", response_model=CustomerGroupRead, status_code=201)
def create_group(
    data: CustomerGroupCreate,
    db: Session = Depends(get_db),
):
    name = data.name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Group name cannot be empty",
        )

    existing = db.query(CustomerGroup).filter(
        CustomerGroup.name.ilike(name)
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="This group name already exists",
        )

    group = CustomerGroup(name=name)
    db.add(group)

    try:
        db.commit()
        db.refresh(group)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This group name already exists",
        )

    return group


@router.get("/", response_model=list[CustomerGroupRead])
def list_groups(db: Session = Depends(get_db)):
    return db.query(CustomerGroup).order_by(
        CustomerGroup.name
    ).all()


@router.get("/{group_id}", response_model=CustomerGroupDetail)
def get_group(
    group_id: int,
    db: Session = Depends(get_db),
):
    group = db.query(CustomerGroup).filter(
        CustomerGroup.id == group_id
    ).first()

    if group is None:
        raise HTTPException(
            status_code=404,
            detail="Group not found",
        )

    return group


@router.put("/{group_id}", response_model=CustomerGroupRead)
def rename_group(
    group_id: int,
    data: CustomerGroupCreate,
    db: Session = Depends(get_db),
):
    group = db.query(CustomerGroup).filter(
        CustomerGroup.id == group_id
    ).first()

    if group is None:
        raise HTTPException(
            status_code=404,
            detail="Group not found",
        )

    name = data.name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Group name cannot be empty",
        )

    duplicate = db.query(CustomerGroup).filter(
        CustomerGroup.name.ilike(name),
        CustomerGroup.id != group_id,
    ).first()

    if duplicate:
        raise HTTPException(
            status_code=409,
            detail="This group name already exists",
        )

    group.name = name

    try:
        db.commit()
        db.refresh(group)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This group name already exists",
        )

    return group


@router.patch(
    "/{group_id}/deactivate",
    response_model=CustomerGroupRead,
)
def deactivate_group(
    group_id: int,
    db: Session = Depends(get_db),
):
    group = db.query(CustomerGroup).filter(
        CustomerGroup.id == group_id
    ).first()

    if group is None:
        raise HTTPException(
            status_code=404,
            detail="Group not found",
        )

    group.is_active = False
    db.commit()
    db.refresh(group)

    return group


@router.patch(
    "/{group_id}/activate",
    response_model=CustomerGroupRead,
)
def activate_group(
    group_id: int,
    db: Session = Depends(get_db),
):
    group = db.query(CustomerGroup).filter(
        CustomerGroup.id == group_id
    ).first()

    if group is None:
        raise HTTPException(
            status_code=404,
            detail="Group not found",
        )

    group.is_active = True
    db.commit()
    db.refresh(group)

    return group


@router.put(
    "/{group_id}/customers/{customer_id}",
    response_model=CustomerGroupDetail,
)
def assign_customer(
    group_id: int,
    customer_id: int,
    db: Session = Depends(get_db),
):
    group = db.query(CustomerGroup).filter(
        CustomerGroup.id == group_id
    ).first()

    if group is None:
        raise HTTPException(
            status_code=404,
            detail="Group not found",
        )

    if not group.is_active:
        raise HTTPException(
            status_code=400,
            detail="Cannot assign a customer to an inactive group",
        )

    customer = db.query(Customer).filter(
        Customer.id == customer_id
    ).first()

    if customer is None:
        raise HTTPException(
            status_code=404,
            detail="Customer not found",
        )

    if not customer.is_active:
        raise HTTPException(
            status_code=400,
            detail="Cannot assign an inactive customer",
        )

    # Un client ne peut appartenir qu'à un seul groupe.
    customer.group_id = group.id

    db.commit()
    db.refresh(group)

    return group


@router.delete(
    "/{group_id}/customers/{customer_id}",
    response_model=CustomerGroupDetail,
)
def remove_customer(
    group_id: int,
    customer_id: int,
    db: Session = Depends(get_db),
):
    group = db.query(CustomerGroup).filter(
        CustomerGroup.id == group_id
    ).first()

    if group is None:
        raise HTTPException(
            status_code=404,
            detail="Group not found",
        )

    customer = db.query(Customer).filter(
        Customer.id == customer_id,
        Customer.group_id == group_id,
    ).first()

    if customer is None:
        raise HTTPException(
            status_code=404,
            detail="Customer is not assigned to this group",
        )

    customer.group_id = None

    db.commit()
    db.refresh(group)

    return group
