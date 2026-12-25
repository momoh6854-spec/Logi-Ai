import re
import unicodedata


def normalize_company_name(value):
    """Normalize a company name for reliable exact comparison."""

    if value is None:
        return ""

    value = str(value).strip().casefold()

    value = unicodedata.normalize("NFKD", value)
    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )

    value = re.sub(r"[^a-z0-9]+", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def find_customer_match(company_name, customers):
    """
    Find an exact normalized customer-name match.

    Never selects between multiple customers automatically.
    """

    normalized_name = normalize_company_name(company_name)

    if not normalized_name:
        return {
            "status": "unknown",
            "customer": None,
            "reason": "Company name is missing.",
        }

    matches = [
        customer
        for customer in customers
        if normalize_company_name(customer.name) == normalized_name
    ]

    if len(matches) == 1:
        customer = matches[0]

        return {
            "status": "suggested",
            "customer": customer,
            "reason": "Exact normalized customer name match.",
        }

    if len(matches) > 1:
        return {
            "status": "ambiguous",
            "customer": None,
            "reason": "Several customers have the same normalized name.",
        }

    return {
        "status": "unknown",
        "customer": None,
        "reason": "No exact customer name match found.",
    }
