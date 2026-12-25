
import re
import unicodedata


FIELD_ALIASES = {
    "reference": [
        "Numéro de transport",
        "Numero de transport",
        "Référence transport",
        "Reference transport",
        "Transport reference",
    ],

    # Monthly reference date: requested delivery date.
    "transport_date": [
        "Date de livraison demandée",
        "Date de livraison demandee",
    ],

    "creation_date": [
        "Date de création",
        "Date de creation",
    ],

    "planned_delivery_date": [
        "Date de livraison planifiée",
        "Date de livraison planifiee",
    ],

    "actual_delivery_date": [
        "Date de fin de livraison",
    ],

    "pickup_company": [
        "Société d'enlèvement",
        "Societe d'enlevement",
    ],

    "pickup_address": [
        "Adresse d'enlèvement",
        "Adresse d'enlevement",
    ],

    "pickup_city": [
        "Ville d'enlèvement",
        "Ville d'enlevement",
    ],

    "delivery_company": [
        "Société de livraison",
        "Societe de livraison",
    ],

    "delivery_address": [
        "Adresse de livraison",
    ],

    "delivery_city": [
        "Ville de livraison",
    ],

    "status": [
        "Statut",
        "Status",
    ],

    # IMPORTANT: only Prix facturé is used as the HT amount.
    "amount_ht": [
        "Prix facturé",
        "Prix facture",
    ],

    # Informational fields only. Never use as replacement prices.
    "effective_price": [
        "Prix effectif",
    ],

    "agreed_price": [
        "Prix convenu",
    ],
}


def normalize_column(value: str) -> str:
    value = str(value).strip().lower()

    value = unicodedata.normalize("NFKD", value)

    value = "".join(
        char
        for char in value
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
            normalize_column(alias)
            for alias in aliases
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
