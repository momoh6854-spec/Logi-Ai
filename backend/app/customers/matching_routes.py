from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import (
    Customer,
    ImportBatch,
    Transport,
)
from app.customers.matching import (
    find_customer_match,
    normalize_company_name,
)


router = APIRouter(
    prefix="/customer-matching",
    tags=["Customer Matching"],
)


class ManualCustomerAssignment(BaseModel):
    customer_id: int = Field(gt=0)


def get_company_names(transport):
    """Collect all distinct pickup and delivery companies."""

    companies = {}

    for stage in transport.stages:
        for field in ("pickup_company", "delivery_company"):
            name = getattr(stage, field, None)

            if name:
                normalized = normalize_company_name(name)

                if normalized:
                    companies.setdefault(normalized, name.strip())

    return list(companies.values())


def build_transport_match(transport, customers):
    """Generate suggestions without changing database assignments."""

    company_results = []

    for company_name in get_company_names(transport):
        match = find_customer_match(company_name, customers)
        customer = match["customer"]

        company_results.append({
            "company_name": company_name,
            "status": match["status"],
            "reason": match["reason"],
            "customer_id": customer.id if customer else None,
            "customer_name": customer.name if customer else None,
            "group_id": (
                customer.group_id
                if customer and customer.group_id
                else None
            ),
            "group_name": (
                customer.group.name
                if customer and customer.group
                else None
            ),
        })

    suggested_ids = {
        result["customer_id"]
        for result in company_results
        if result["customer_id"] is not None
    }

    has_uncertain_match = any(
        result["status"] in {"unknown", "ambiguous"}
        for result in company_results
    )

    if has_uncertain_match or len(suggested_ids) > 1:
        overall_status = "needs_review"
        suggested_customer_id = None

    elif len(suggested_ids) == 1:
        overall_status = "suggested"
        suggested_customer_id = next(iter(suggested_ids))

    else:
        overall_status = "unknown"
        suggested_customer_id = None

    return {
        "transport_id": transport.id,
        "reference": transport.reference,
        "current_customer_id": transport.customer_id,
        "suggested_customer_id": suggested_customer_id,
        "status": overall_status,
        "companies": company_results,
        "automatically_assigned": False,
    }


@router.get("/preview/{import_id}")
def preview_customer_matches(
    import_id: str,
    db: Session = Depends(get_db),
):
    """Preview customer and group matches for a saved import."""

    batch = (
        db.query(ImportBatch)
        .filter(ImportBatch.import_id == import_id)
        .first()
    )

    if not batch:
        raise HTTPException(
            status_code=404,
            detail="Import batch not found.",
        )

    customers = (
        db.query(Customer)
        .filter(Customer.is_active.is_(True))
        .all()
    )

    transports = (
        db.query(Transport)
        .filter(Transport.import_batch_id == batch.id)
        .all()
    )

    results = [
        build_transport_match(transport, customers)
        for transport in transports
    ]

    return {
        "import_id": import_id,
        "total_transports": len(results),
        "suggested": sum(
            item["status"] == "suggested" for item in results
        ),
        "needs_review": sum(
            item["status"] == "needs_review" for item in results
        ),
        "unknown": sum(
            item["status"] == "unknown" for item in results
        ),
        "results": results,
        "automatic_assignments": 0,
    }


@router.patch("/transports/{transport_id}/customer")
def manually_assign_customer(
    transport_id: int,
    assignment: ManualCustomerAssignment,
    db: Session = Depends(get_db),
):
    """Assign a customer only after an explicit manual decision."""

    transport = (
        db.query(Transport)
        .filter(Transport.id == transport_id)
        .first()
    )

    if not transport:
        raise HTTPException(
            status_code=404,
            detail="Transport not found.",
        )

    customer = (
        db.query(Customer)
        .filter(
            Customer.id == assignment.customer_id,
            Customer.is_active.is_(True),
        )
        .first()
    )

    if not customer:
        raise HTTPException(
            status_code=404,
            detail="Active customer not found.",
        )

    transport.customer_id = customer.id

    db.commit()
    db.refresh(transport)

    return {
        "message": "Customer assigned successfully.",
        "transport_id": transport.id,
        "customer_id": customer.id,
        "customer_name": customer.name,
        "group_id": customer.group_id,
        "group_name": (
            customer.group.name
            if customer.group
            else None
        ),
        "needs_review": transport.needs_review,
    }
