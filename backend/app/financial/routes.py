from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.models import Transport, Customer


router = APIRouter(
    prefix="/financial",
    tags=["Financial Calculations"],
)


CENT = Decimal("0.01")
DEFAULT_VAT_RATE = Decimal("20.00")

VALID_CATEGORIES = {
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


def money(value):
    return Decimal(str(value)).quantize(
        CENT,
        rounding=ROUND_HALF_UP,
    )


def is_cancelled(transport):
    status = (transport.status or "").strip().casefold()
    return status in CANCELLED_STATUSES


def calculate_tax(amount_ht, vat_rate):
    amount_ht = money(amount_ht)
    vat = money(amount_ht * vat_rate / Decimal("100"))
    ttc = money(amount_ht + vat)

    return {
        "total_ht": str(amount_ht),
        "vat": str(vat),
        "total_ttc": str(ttc),
    }


def calculate_monthly_financials(
    year: int,
    month: int,
    db: Session,
    vat_rate: Decimal = DEFAULT_VAT_RATE,
):
    if month < 1 or month > 12:
        raise ValueError("Month must be between 1 and 12.")

    if year < 2000 or year > 2100:
        raise ValueError("Year must be between 2000 and 2100.")

    vat_rate = Decimal(str(vat_rate))

    if not vat_rate.is_finite() or vat_rate < 0 or vat_rate > 100:
        raise ValueError("VAT rate must be between 0 and 100.")

    transports = (
        db.query(Transport)
        .options(
            joinedload(Transport.customer).joinedload(Customer.group)
        )
        .all()
    )

    included = []

    exclusions = {
        "cancelled": 0,
        "unapproved": 0,
        "missing_price": 0,
        "invalid_price": 0,
        "missing_customer": 0,
        "inactive_customer": 0,
        "invalid_category": 0,
    }

    missing_date_count = 0
    dated_transport_count = 0

    for transport in transports:

        # The requested delivery date is the only reporting date.
        if transport.transport_date is None:
            missing_date_count += 1
            continue

        if (
            transport.transport_date.year != year
            or transport.transport_date.month != month
        ):
            continue

        dated_transport_count += 1

        if is_cancelled(transport):
            exclusions["cancelled"] += 1
            continue

        if transport.needs_review:
            exclusions["unapproved"] += 1
            continue

        if transport.amount_ht is None:
            exclusions["missing_price"] += 1
            continue

        try:
            amount = Decimal(str(transport.amount_ht))

            if not amount.is_finite() or amount < 0:
                exclusions["invalid_price"] += 1
                continue

            amount = money(amount)

        except Exception:
            exclusions["invalid_price"] += 1
            continue

        if transport.customer_id is None or transport.customer is None:
            exclusions["missing_customer"] += 1
            continue

        if not transport.customer.is_active:
            exclusions["inactive_customer"] += 1
            continue

        category = (transport.category or "").strip().upper()

        if category not in VALID_CATEGORIES:
            exclusions["invalid_category"] += 1
            continue

        included.append({
            "transport": transport,
            "amount_ht": amount,
            "category": category,
        })

    total_ht = sum(
        (item["amount_ht"] for item in included),
        Decimal("0.00"),
    )
    total_ht = money(total_ht)

    vat_totals = calculate_tax(total_ht, vat_rate)

    category_totals = {
        category: Decimal("0.00")
        for category in sorted(VALID_CATEGORIES)
    }

    customer_totals = defaultdict(
        lambda: Decimal("0.00")
    )

    group_totals = defaultdict(
        lambda: Decimal("0.00")
    )

    for item in included:
        transport = item["transport"]
        amount = item["amount_ht"]
        category = item["category"]
        customer = transport.customer

        category_totals[category] += amount

        customer_totals[
            (customer.id, customer.name, customer.group_id,
             customer.group.name if customer.group else None)
        ] += amount

        if customer.group:
            group_key = (
                customer.group.id,
                customer.group.name,
            )
        else:
            group_key = (None, "Sans groupe")

        group_totals[group_key] += amount

    categories = {}

    for category, amount in category_totals.items():
        categories[category] = calculate_tax(
            amount,
            vat_rate,
        )

    customers = []

    for key, amount in sorted(
        customer_totals.items(),
        key=lambda item: item[0][1].casefold(),
    ):
        customer_id, customer_name, group_id, group_name = key

        customers.append({
            "customer_id": customer_id,
            "customer_name": customer_name,
            "group_id": group_id,
            "group_name": group_name,
            **calculate_tax(amount, vat_rate),
        })

    groups = []

    for key, amount in sorted(
        group_totals.items(),
        key=lambda item: item[0][1].casefold(),
    ):
        group_id, group_name = key

        groups.append({
            "group_id": group_id,
            "group_name": group_name,
            **calculate_tax(amount, vat_rate),
        })

    included_count = len(included)
    excluded_count = sum(exclusions.values())

    return {
        "period": {
            "year": year,
            "month": month,
            "date_field": "Date de livraison demandée",
        },
        "accounting": {
            "currency": "EUR",
            "vat_rate_percent": str(vat_rate),
            "price_source": "Prix facturé",
            **vat_totals,
        },
        "transport_counts": {
            "included": included_count,
            "excluded": excluded_count,
            "dated_transports_in_month": dated_transport_count,
            "transports_without_requested_date": missing_date_count,
        },
        "categories": categories,
        "customers": customers,
        "customer_groups": groups,
        "exclusions": exclusions,
        "checks": {
            "calculations_use_decimal": True,
            "cancelled_transports_excluded": True,
            "unapproved_transports_excluded": True,
            "missing_prices_never_treated_as_zero": True,
            "requested_delivery_date_only": True,
            "transport_stages_counted_as_separate_transports": False,
        },
    }


@router.get("/monthly")
def monthly_financial_report(
    year: int = Query(ge=2000, le=2100),
    month: int = Query(ge=1, le=12),
    vat_rate: Decimal = Query(
        default=DEFAULT_VAT_RATE,
        ge=0,
        le=100,
    ),
    db: Session = Depends(get_db),
):
    try:
        return calculate_monthly_financials(
            year=year,
            month=month,
            db=db,
            vat_rate=vat_rate,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )
