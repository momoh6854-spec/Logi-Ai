
from datetime import date, datetime
from decimal import Decimal, InvalidOperation


def parse_transport_date(value) -> date | None:
    if value is None or str(value).strip() == "":
        return None

    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    text = str(value).strip()

    formats = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%Y-%m-%d %H:%M:%S",
        "%d/%m/%Y %H:%M:%S",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    return None


def parse_amount(value) -> Decimal | None:
    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    text = (
        text.replace("\u202f", "")
        .replace("\xa0", "")
        .replace(" ", "")
        .replace("€", "")
    )

    # French format: 1.234,56 -> 1234.56
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")

    # French decimal format: 1234,56 -> 1234.56
    elif "," in text:
        text = text.replace(",", ".")

    # Thousands separator: 1.234 -> 1234
    elif "." in text:
        parts = text.split(".")
        if len(parts) > 2:
            text = "".join(parts[:-1]) + "." + parts[-1]
        elif len(parts[-1]) == 3 and len(parts[0]) <= 3:
            text = "".join(parts)

    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None

    if not amount.is_finite():
        return None

    return amount


def validate_transport_row(row: dict, mapping: dict) -> list[str]:
    errors = []

    reference_column = mapping.get("reference")

    if not reference_column:
        errors.append("Missing column: transport reference")
    elif not row.get(reference_column):
        errors.append("Missing transport reference")

    date_column = mapping.get("transport_date")

    if not date_column:
        errors.append("Missing column: transport date")
    elif parse_transport_date(row.get(date_column)) is None:
        errors.append("Missing or invalid transport date")

    pickup_column = mapping.get("pickup_company")

    if not pickup_column:
        errors.append("Missing column: pickup company")
    elif not row.get(pickup_column):
        errors.append("Missing pickup company")

    delivery_column = mapping.get("delivery_company")

    if not delivery_column:
        errors.append("Missing column: delivery company")
    elif not row.get(delivery_column):
        errors.append("Missing delivery company")

    amount_column = mapping.get("amount_ht")

    if not amount_column:
        errors.append("Missing column: Prix facturé")
    else:
        amount = parse_amount(row.get(amount_column))

        if amount is None:
            errors.append("Missing or invalid Prix facturé (HT)")
        elif amount < 0:
            errors.append("Prix facturé cannot be negative")

    return errors
