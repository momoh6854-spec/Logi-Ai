import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import ImportBatch, Transport, TransportStage
from app.imports.service import parse_import_file
from app.classification.import_classifier import classify_imported_table


router = APIRouter(prefix="/imports", tags=["Dashdoc Import"])

IMPORT_FOLDER = Path("storage/imports")
SUPPORTED_EXTENSIONS = {".xlsx", ".csv", ".pdf"}


def find_import_file(import_id: str) -> Path:
    """Find the original uploaded file using its import UUID."""

    for extension in SUPPORTED_EXTENSIONS:
        candidate = IMPORT_FOLDER / f"{import_id}{extension}"

        if candidate.is_file():
            return candidate

    raise HTTPException(
        status_code=404,
        detail="Original import file not found.",
    )


def extract_tables(parsed):
    """Normalize the different possible parser result structures."""

    if isinstance(parsed, list):
        return parsed

    if not isinstance(parsed, dict):
        raise ValueError("Invalid parser result.")

    tables = parsed.get("tables")

    if isinstance(tables, list):
        return tables

    if "columns" in parsed and "rows" in parsed:
        return [parsed]

    extracted = parsed.get("extracted_data")

    if isinstance(extracted, dict):
        return extract_tables(extracted)

    if isinstance(extracted, list):
        return extracted

    raise ValueError("No readable tables were found in the import.")


def clean_text(value):
    if value is None:
        return None

    value = str(value).strip()

    return value or None


def normalize_status(value):
    value = clean_text(value)

    if not value:
        return ""

    return value.casefold().strip()


def is_cancelled(value):
    return normalize_status(value) in {
        "annulé",
        "annule",
        "cancelled",
        "canceled",
    }


def parse_import_date(value):
    """Accept only a valid ISO date produced from the requested date field."""

    if not value:
        return None

    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


def parse_import_amount(value):
    """Convert an already-normalized amount into Decimal."""

    if value is None or str(value).strip() == "":
        return None

    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError):
        return None

    if not amount.is_finite() or amount < 0:
        return None

    return amount


def collect_validation_errors(rows, parent_amount):
    errors = []

    for row in rows:
        row_errors = row.get("validation_errors") or []

        if isinstance(row_errors, str):
            row_errors = [row_errors]

        for message in row_errors:
            message = str(message).strip()

            if not message:
                continue

            # A multi-stage transport can have its price on only one row.
            # Do not flag the other rows as missing a parent-level price.
            if (
                parent_amount is not None
                and "prix facturé" in message.casefold()
                and ("manquant" in message.casefold()
                     or "missing" in message.casefold())
            ):
                continue

            errors.append(message)

    return list(dict.fromkeys(errors))


def prepare_transport(reference, rows):
    """Build one parent transport and its separate stages."""

    errors = []

    # The requested delivery date is the only permitted monthly date.
    dates = [parse_import_date(row.get("transport_date")) for row in rows]
    valid_dates = {value for value in dates if value is not None}

    if len(valid_dates) == 1 and all(value is not None for value in dates):
        transport_date = next(iter(valid_dates))
    else:
        transport_date = None
        errors.append(
            "Missing or inconsistent Date de livraison demandée."
        )

    # Only Prix facturé is used for the transport price.
    amounts = [
        parse_import_amount(row.get("amount_ht"))
        for row in rows
        if row.get("amount_ht") is not None
        and str(row.get("amount_ht")).strip() != ""
    ]

    invalid_amount_present = any(
        row.get("amount_ht") is not None
        and str(row.get("amount_ht")).strip() != ""
        and parse_import_amount(row.get("amount_ht")) is None
        for row in rows
    )

    unique_amounts = set(amounts)

    if len(unique_amounts) == 1 and not invalid_amount_present:
        amount_ht = next(iter(unique_amounts))
    elif len(unique_amounts) == 0:
        amount_ht = None
        errors.append("Missing Prix facturé.")
    else:
        amount_ht = None
        errors.append("Invalid or conflicting Prix facturé values.")

    # A transport is canceled only if every stage explicitly says so.
    statuses = [normalize_status(row.get("status")) for row in rows]

    if statuses and all(status and is_cancelled(status) for status in statuses):
        is_transport_cancelled = True
        status = "Annulé"
    else:
        is_transport_cancelled = False
        distinct_statuses = set(statuses)

        if (
            any(not value for value in statuses)
            or len(distinct_statuses) > 1
            or any(is_cancelled(value) for value in statuses)
        ):
            errors.append("Missing or inconsistent transport statuses.")

        non_empty_statuses = [
            clean_text(row.get("status"))
            for row in rows
            if clean_text(row.get("status"))
        ]
        status = (
            non_empty_statuses[0]
            if len(set(non_empty_statuses)) == 1
            else "À vérifier"
        )

    # Category and customer assignment are deliberately not guessed.
    category = None
    errors.append("Transport category requires classification review.")

    errors.extend(collect_validation_errors(rows, amount_ht))
    errors = list(dict.fromkeys(errors))

    return {
        "reference": reference,
        "transport_date": transport_date,
        "amount_ht": amount_ht,
        "status": status,
        "is_cancelled": is_transport_cancelled,
        "category": category,
        "needs_review": bool(errors),
        "validation_errors": errors,
    }


def save_import(db: Session, import_id: str, file_path: Path):
    """Persist an uploaded import, its parent transports and all stages."""

    existing_batch = (
        db.query(ImportBatch)
        .filter(ImportBatch.import_id == import_id)
        .first()
    )

    if existing_batch:
        return {
            "message": "This import has already been saved.",
            "import_id": import_id,
            "batch_id": existing_batch.id,
            "status": existing_batch.status,
            "already_saved": True,
        }

    parsed = parse_import_file(file_path)
    tables = extract_tables(parsed)

    grouped_rows = defaultdict(list)
    rejected_rows = 0

    for table in tables:
        classified = classify_imported_table(table)

        for row in classified.get("results", []):
            reference = clean_text(row.get("reference"))

            if not reference:
                rejected_rows += 1
                continue

            grouped_rows[reference].append(row)

    batch = ImportBatch(
        import_id=import_id,
        original_filename=file_path.name,
        saved_filename=file_path.name,
        status="processing",
    )

    db.add(batch)
    db.flush()

    transports_saved = 0
    stages_saved = 0
    transports_requiring_review = 0

    for reference, rows in grouped_rows.items():
        prepared = prepare_transport(reference, rows)

        transport = Transport(
            reference=prepared["reference"],
            import_batch_id=batch.id,
            transport_date=prepared["transport_date"],
            category=prepared["category"],
            amount_ht=prepared["amount_ht"],
            customer_id=None,
            status=prepared["status"],
            needs_review=prepared["needs_review"],
            validation_errors=json.dumps(
                prepared["validation_errors"],
                ensure_ascii=False,
            ),
        )

        db.add(transport)
        db.flush()

        # Preserve every source row as a separate stage.
        for stage_number, row in enumerate(rows, start=1):
            stage = TransportStage(
                transport_id=transport.id,
                row_number=row.get("row_number"),
                stage_number=stage_number,
                pickup_company=clean_text(row.get("pickup_company")),
                pickup_address=clean_text(row.get("pickup_address")),
                pickup_city=clean_text(row.get("pickup_city")),
                delivery_company=clean_text(row.get("delivery_company")),
                delivery_address=clean_text(row.get("delivery_address")),
                delivery_city=clean_text(row.get("delivery_city")),
            )

            db.add(stage)
            stages_saved += 1

        transports_saved += 1

        if prepared["needs_review"]:
            transports_requiring_review += 1

    if transports_requiring_review or rejected_rows:
        batch.status = "saved_with_review"
    else:
        batch.status = "saved"

    db.commit()
    db.refresh(batch)

    return {
        "message": "Import saved successfully.",
        "import_id": import_id,
        "batch_id": batch.id,
        "status": batch.status,
        "transports_saved": transports_saved,
        "stages_saved": stages_saved,
        "transports_requiring_review": transports_requiring_review,
        "rows_without_reference": rejected_rows,
        "already_saved": False,
    }


@router.post("/{import_id}/save")
def save_uploaded_import(
    import_id: str,
    db: Session = Depends(get_db),
):
    """Save an uploaded Dashdoc file into the database."""

    try:
        validated_id = str(UUID(import_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid import ID.",
        )

    file_path = find_import_file(validated_id)

    try:
        return save_import(db, validated_id, file_path)

    except HTTPException:
        db.rollback()
        raise

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Import could not be saved: {str(exc)}",
        )
