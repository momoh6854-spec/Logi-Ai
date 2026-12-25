import re
import unicodedata


FIELD_ALIASES = {
    "reference": [
        "reference", "transport reference", "numero transport",
        "n transport", "order reference", "id transport"
    ],
    "transport_date": [
        "date", "transport date", "date transport",
        "date livraison", "delivery date"
    ],
    "customer": [
        "customer", "client", "nom client",
        "customer name", "donneur ordre"
    ],
    "category": [
        "category", "type", "type transport",
        "categorie", "service"
    ],
    "amount_ht": [
        "amount", "price", "prix", "montant",
        "amount ht", "prix ht", "montant ht"
    ],
}


def normalize_column(value: str) -> str:
    value = str(value).strip().lower()
    value = unicodedata.normalize("NFKD", value)
    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def detect_columns(columns: list[str]) -> dict:
    detected = {}
    normalized_columns = {
        normalize_column(column): column
        for column in columns
    }

    for field, aliases in FIELD_ALIASES.items():
        normalized_aliases = [
            normalize_column(alias) for alias in aliases
        ]

        match = next(
            (
                normalized_columns[alias]
                for alias in normalized_aliases
                if alias in normalized_columns
            ),
            None,
        )

        detected[field] = match

    return detected
