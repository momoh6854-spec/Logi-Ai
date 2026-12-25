from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.classification.mapping import detect_columns
from app.classification.validation import validate_transport_row
from app.classification.classifier import classify_transport, CATEGORIES
from app.classification.import_classifier import classify_imported_table
from app.imports.service import parse_import_file


router = APIRouter(
    prefix="/classification",
    tags=["Classification and Validation"],
)

IMPORT_DIR = Path("storage/imports")
ALLOWED_EXTENSIONS = {".xlsx", ".csv", ".pdf"}


class MappingRequest(BaseModel):
    columns: list[str]
    rows: list[dict]


class TransportClassificationRequest(BaseModel):
    reference: str
    source_category: str | None = None
    description: str | None = None
    manual_category: str | None = None


class ClassificationBatchRequest(BaseModel):
    transports: list[TransportClassificationRequest]


@router.post("/preview")
def preview_import(data: MappingRequest):

    if not data.columns:
        raise HTTPException(
            status_code=400,
            detail="No columns provided",
        )

    mapping = detect_columns(data.columns)
    results = []

    for index, row in enumerate(data.rows):
        errors = validate_transport_row(row, mapping)

        results.append({
            "row_number": index + 1,
            "valid": len(errors) == 0,
            "errors": errors,
        })

    return {
        "detected_mapping": mapping,
        "total_rows": len(data.rows),
        "valid_rows": sum(
            1 for result in results if result["valid"]
        ),
        "invalid_rows": sum(
            1 for result in results if not result["valid"]
        ),
        "validation_results": results,
    }


@router.post("/import-preview/{import_id}")
def preview_uploaded_import(import_id: str):

    try:
        UUID(import_id)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid import ID",
        )

    file_path = None
    extension = None

    for allowed_extension in ALLOWED_EXTENSIONS:
        candidate = IMPORT_DIR / f"{import_id}{allowed_extension}"

        if candidate.is_file():
            file_path = candidate
            extension = allowed_extension
            break

    if file_path is None:
        raise HTTPException(
            status_code=404,
            detail="Imported file not found",
        )

    try:
        extracted = parse_import_file(file_path, extension)
    except Exception:
        raise HTTPException(
            status_code=422,
            detail="Could not extract the uploaded file",
        )

    table_results = []

    for table in extracted.get("tables", []):
        columns = table.get("columns", [])
        rows = table.get("rows", [])

        mapping = detect_columns(columns)
        results = []

        for index, row in enumerate(rows):
            errors = validate_transport_row(row, mapping)

            results.append({
                "row_number": index + 1,
                "valid": len(errors) == 0,
                "errors": errors,
            })

        table_results.append({
            "table": table.get("name"),
            "columns": columns,
            "detected_mapping": mapping,
            "total_rows": len(rows),
            "valid_rows": sum(
                1 for result in results if result["valid"]
            ),
            "invalid_rows": sum(
                1 for result in results if not result["valid"]
            ),
            "validation_results": results,
            "preview_rows": rows[:10],
        })

    return {
        "import_id": import_id,
        "format": extracted.get("format"),
        "status": "preview_completed",
        "tables": table_results,
        "pages_without_tables": extracted.get(
            "pages_without_tables", []
        ),
        "saved_original": True,
        "database_imported": False,
    }


@router.post("/classify")
def classify_transports(data: ClassificationBatchRequest):

    results = []

    for transport in data.transports:
        classification = classify_transport(
            source_category=transport.source_category,
            description=transport.description,
            manual_category=transport.manual_category,
        )

        results.append({
            "reference": transport.reference,
            **classification,
        })

    return {
        "total_transports": len(results),
        "classified": sum(
            1 for item in results
            if not item["needs_review"]
        ),
        "requiring_review": sum(
            1 for item in results
            if item["needs_review"]
        ),
        "allowed_categories": sorted(CATEGORIES),
        "results": results,
    }


@router.post("/classify-import/{import_id}")
def classify_uploaded_import(import_id: str):

    try:
        UUID(import_id)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid import ID",
        )

    file_path = None
    extension = None

    for allowed_extension in ALLOWED_EXTENSIONS:
        candidate = IMPORT_DIR / f"{import_id}{allowed_extension}"

        if candidate.is_file():
            file_path = candidate
            extension = allowed_extension
            break

    if file_path is None:
        raise HTTPException(
            status_code=404,
            detail="Imported file not found",
        )

    try:
        extracted = parse_import_file(file_path, extension)
    except Exception:
        raise HTTPException(
            status_code=422,
            detail="Could not read the imported file",
        )

    table_results = [
        classify_imported_table(table)
        for table in extracted.get("tables", [])
    ]

    return {
        "import_id": import_id,
        "status": "classification_completed",
        "total_tables": len(table_results),
        "total_transports": sum(
            table["total_rows"] for table in table_results
        ),
        "classified": sum(
            table["classified"] for table in table_results
        ),
        "requiring_review": sum(
            table["requiring_review"] for table in table_results
        ),
        "tables": table_results,
        "original_file_preserved": True,
    }
