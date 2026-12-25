
from decimal import Decimal

from app.classification.mapping import detect_columns
from app.classification.validation import (
    validate_transport_row,
    parse_transport_date,
    parse_amount,
)


def clean_value(value):
    if value is None:
        return None

    value = str(value).strip()

    return value if value else None


def get_value(row, mapping, field):
    column = mapping.get(field)

    if not column:
        return None

    return clean_value(row.get(column))


def classify_imported_table(table: dict) -> dict:
    columns = table.get("columns", [])
    rows = table.get("rows", [])

    mapping = detect_columns(columns)

    results = []

    for index, row in enumerate(rows, start=1):

        errors = validate_transport_row(row, mapping)

        reference = get_value(row, mapping, "reference")

        requested_date = parse_transport_date(
            row.get(mapping["transport_date"])
        ) if mapping.get("transport_date") else None

        creation_date = parse_transport_date(
            row.get(mapping["creation_date"])
        ) if mapping.get("creation_date") else None

        planned_date = parse_transport_date(
            row.get(mapping["planned_delivery_date"])
        ) if mapping.get("planned_delivery_date") else None

        actual_date = parse_transport_date(
            row.get(mapping["actual_delivery_date"])
        ) if mapping.get("actual_delivery_date") else None

        amount_ht = parse_amount(
            row.get(mapping["amount_ht"])
        ) if mapping.get("amount_ht") else None

        effective_price = parse_amount(
            row.get(mapping["effective_price"])
        ) if mapping.get("effective_price") else None

        agreed_price = parse_amount(
            row.get(mapping["agreed_price"])
        ) if mapping.get("agreed_price") else None

        status = get_value(row, mapping, "status")

        normalized_status = (
            status.casefold() if status else ""
        )

        is_cancelled = normalized_status in {
            "annulé",
            "annule",
            "cancelled",
            "canceled",
        }

        results.append({
            "row_number": index,
            "reference": reference,

            "transport_date": (
                requested_date.isoformat()
                if requested_date else None
            ),

            "creation_date": (
                creation_date.isoformat()
                if creation_date else None
            ),

            "planned_delivery_date": (
                planned_date.isoformat()
                if planned_date else None
            ),

            "actual_delivery_date": (
                actual_date.isoformat()
                if actual_date else None
            ),

            "pickup_company": get_value(
                row, mapping, "pickup_company"
            ),
            "pickup_address": get_value(
                row, mapping, "pickup_address"
            ),
            "pickup_city": get_value(
                row, mapping, "pickup_city"
            ),

            "delivery_company": get_value(
                row, mapping, "delivery_company"
            ),
            "delivery_address": get_value(
                row, mapping, "delivery_address"
            ),
            "delivery_city": get_value(
                row, mapping, "delivery_city"
            ),

            "status": status,
            "is_cancelled": is_cancelled,

            "amount_ht": (
                str(amount_ht)
                if amount_ht is not None else None
            ),

            "effective_price": (
                str(effective_price)
                if effective_price is not None else None
            ),

            "agreed_price": (
                str(agreed_price)
                if agreed_price is not None else None
            ),

            "needs_review": bool(errors),
            "validation_errors": errors,
        })

    active_results = [
        item for item in results
        if not item["is_cancelled"]
    ]

    return {
        "table": table.get("name"),
        "total_rows": len(results),
        "active_transports": len(active_results),
        "cancelled_transports": sum(
            1 for item in results
            if item["is_cancelled"]
        ),
        "requiring_review": sum(
            1 for item in active_results
            if item["needs_review"]
        ),
        "results": results,
        "column_mapping": mapping,
    }
