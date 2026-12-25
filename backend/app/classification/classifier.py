import re
import unicodedata


CATEGORIES = {
    "TOURNEE",
    "EXPRESS",
    "HORS_TOURNEE",
}

CATEGORY_ALIASES = {
    "TOURNEE": "TOURNEE",
    "TOURNEES": "TOURNEE",
    "TOURNEE REGULIERE": "TOURNEE",
    "EXPRESS": "EXPRESS",
    "HORS TOURNEE": "HORS_TOURNEE",
    "HORS_TOURNEE": "HORS_TOURNEE",
    "HORS-TOURNEE": "HORS_TOURNEE",
}


# These are deliberately conservative.
# Add only terms that your business rules confirm.
DEFAULT_KEYWORDS = {
    "TOURNEE": [
        "categorie tournee",
        "type tournee",
        "transport tournee",
    ],
    "EXPRESS": [
        "categorie express",
        "type express",
        "transport express",
    ],
    "HORS_TOURNEE": [
        "categorie hors tournee",
        "type hors tournee",
        "transport hors tournee",
    ],
}


def normalize_text(value):
    if value is None:
        return ""

    value = str(value).strip().upper()

    value = unicodedata.normalize("NFKD", value)
    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )

    value = re.sub(r"[_\-]+", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def normalize_category(value):
    normalized = normalize_text(value)

    return CATEGORY_ALIASES.get(normalized)


def classify_transport(
    description=None,
    manual_category=None,
    **kwargs,
):
    """
    Classify one transport.

    A manual category takes priority.
    Otherwise, only explicit category labels and configured
    business keywords are accepted.
    Ambiguous or unknown cases require human review.
    """

    # Support callers that provide a dictionary.
    if isinstance(description, dict):
        data = description

        manual_category = (
            manual_category
            or data.get("manual_category")
            or data.get("category")
        )

        description = " ".join(
            str(data.get(field) or "")
            for field in (
                "description",
                "libelles",
                "labels",
                "transport_type",
                "category_label",
            )
        )

    # Also accept text passed through common keyword arguments.
    if description is None:
        description = (
            kwargs.get("text")
            or kwargs.get("label")
            or kwargs.get("libelles")
            or kwargs.get("description")
        )

    # Manual classification has priority.
    if manual_category is not None:
        selected = normalize_category(manual_category)

        if selected is None:
            return {
                "category": None,
                "needs_review": True,
                "reason": "Invalid manual category.",
                "matched_keyword": None,
                "source": "manual",
            }

        return {
            "category": selected,
            "needs_review": False,
            "reason": "Manually classified.",
            "matched_keyword": None,
            "source": "manual",
        }

    text = normalize_text(description)

    if not text:
        return {
            "category": None,
            "needs_review": True,
            "reason": "No classification information available.",
            "matched_keyword": None,
            "source": "none",
        }

    # First check whether the whole description is a category label.
    direct_category = normalize_category(text)

    if direct_category:
        return {
            "category": direct_category,
            "needs_review": False,
            "reason": "Explicit category label detected.",
            "matched_keyword": text,
            "source": "automatic",
        }

    matches = []

    for category, keywords in DEFAULT_KEYWORDS.items():
        for keyword in keywords:
            normalized_keyword = normalize_text(keyword)

            if normalized_keyword in text:
                matches.append((category, normalized_keyword))

    matched_categories = {item[0] for item in matches}

    if len(matched_categories) == 1:
        category = next(iter(matched_categories))
        keyword = matches[0][1]

        return {
            "category": category,
            "needs_review": False,
            "reason": "Configured classification keyword detected.",
            "matched_keyword": keyword,
            "source": "automatic",
        }

    if len(matched_categories) > 1:
        return {
            "category": None,
            "needs_review": True,
            "reason": "Conflicting classification keywords detected.",
            "matched_keyword": None,
            "source": "automatic",
        }

    return {
        "category": None,
        "needs_review": True,
        "reason": "No reliable classification rule matched.",
        "matched_keyword": None,
        "source": "none",
    }
