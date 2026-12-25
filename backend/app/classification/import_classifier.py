from app.classification.classifier import classify_transport
from app.classification.mapping import detect_columns


def classify_imported_table(table: dict) -> dict:
    columns = table.get("columns", [])
    rows = table.get("rows", [])

    mapping = detect_columns(columns)

    results = []

    for index, row in enumerate(rows):
        source_category = None
        description = None

        category_column = mapping.get("category")

        if category_column:
            source_category = row.get(category_column)

        description_column = next(
            (
                column for column in columns
                if str(column).strip().lower()
                in ["description", "commentaire", "libelle", "libellé"]
            ),
            None,
        )

        if description_column:
            description = row.get(description_column)

        classification = classify_transport(
            source_category=source_category,
            description=description,
        )

        reference_column = mapping.get("reference")

        reference = (
            row.get(reference_column)
            if reference_column
            else None
        )

        results.append({
            "row_number": index + 1,
            "reference": reference,
            "source_category": source_category,
            "description": description,
            **classification,
        })

    return {
        "table": table.get("name"),
        "total_rows": len(results),
        "classified": sum(
            1 for item in results
            if not item["needs_review"]
        ),
        "requiring_review": sum(
            1 for item in results
            if item["needs_review"]
        ),
        "results": results,
    }
