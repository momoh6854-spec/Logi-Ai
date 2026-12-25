import re
import unicodedata


CATEGORIES = {
    "TOURNEE",
    "EXPRESS",
    "HORS_TOURNEE",
    "OTHER",
}

# Initial rules only. Adapt these keywords to your actual business rules.
CLASSIFICATION_RULES = {
    "HORS_TOURNEE": [
        "hors tournee",
        "hors-tournee",
        "outside regular route",
    ],
    "EXPRESS": [
        "express",
        "urgent",
        "urgence",
    ],
    "TOURNEE": [
        "tournee",
        "regular route",
        "scheduled route",
    ],
    "OTHER": [
        "other",
        "autre",
    ],
}


def normalize_text(value: str | None) -> str:
    if not value:
        return ""

    value = unicodedata.normalize("NFKD", str(value).lower())
    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )

    value = re.sub(r"[^a-z0-9]+", " ", value)

    return " ".join(value.split())


def classify_transport(
    source_category: str | None = None,
    description: str | None = None,
    manual_category: str | None = None,
) -> dict:

    if manual_category:
        category = manual_category.strip().upper()

        if category not in CATEGORIES:
            return {
                "category": "UNCLASSIFIED",
                "status": "invalid_manual_category",
                "needs_review": True,
                "reason": "Manual category is not supported",
            }

        return {
            "category": category,
            "status": "manually_classified",
            "needs_review": False,
            "reason": "Category set manually",
        }

    source_text = normalize_text(source_category)
    description_text = normalize_text(description)

    matches = []

    for category, keywords in CLASSIFICATION_RULES.items():
        for keyword in keywords:
            normalized_keyword = normalize_text(keyword)

            if (
                normalized_keyword in source_text
                or normalized_keyword in description_text
            ):
                matches.append(category)
                break

    if "HORS_TOURNEE" in matches:
        matches = [
            category for category in matches
            if category != "TOURNEE"
        ]

    matches = list(dict.fromkeys(matches))

    if len(matches) == 1:
        return {
            "category": matches[0],
            "status": "automatically_classified",
            "needs_review": False,
            "reason": "One classification rule matched",
        }

    if len(matches) > 1:
        return {
            "category": "UNCLASSIFIED",
            "status": "ambiguous",
            "needs_review": True,
            "reason": "Several classification rules matched",
        }

    return {
        "category": "UNCLASSIFIED",
        "status": "unclassified",
        "needs_review": True,
        "reason": "No classification rule matched",
    }
