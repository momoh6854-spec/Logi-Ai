from datetime import date
from decimal import Decimal, InvalidOperation


REQUIRED_FIELDS = [
    "reference",
    "transport_date",
    "customer",
]


def validate_transport_row(row: dict, mapping: dict) -> list[str]:
    errors = []

    for field in REQUIRED_FIELDS:
        column = mapping.get(field)

        if not column:
            errors.append(f"Missing column mapping: {field}")
            continue

        value = row.get(column)

        if value is None or str(value).strip() == "":
            errors.append(f"Missing value: {field}")

    date_column = mapping.get("transport_date")

    if date_column and row.get(date_column):
        try:
            date.fromisoformat(str(row[date_column])[:10])
        except ValueError:
            errors.append("Invalid date format")

    amount_column = mapping.get("amount_ht")

    if amount_column and row.get(amount_column):
        try:
            Decimal(str(row[amount_column]).replace(",", "."))
        except InvalidOperation:
            errors.append("Invalid amount")

    return errors
