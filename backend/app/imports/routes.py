from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, UploadFile, File, HTTPException

from app.imports.service import parse_import_file

router = APIRouter(prefix="/imports", tags=["Dashdoc Import"])

IMPORT_DIR = Path("storage/imports")
MAX_FILE_SIZE = 20 * 1024 * 1024
ALLOWED_EXTENSIONS = {".xlsx", ".csv", ".pdf"}


@router.post("/upload")
async def upload_import(file: UploadFile = File(...)):
    original_name = file.filename or "uploaded_file"
    extension = Path(original_name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only XLSX, CSV and PDF files are supported",
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(status_code=400, detail="The file is empty")

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File too large. Maximum size is 20 MB",
        )

    IMPORT_DIR.mkdir(parents=True, exist_ok=True)

    import_id = str(uuid4())
    saved_name = f"{import_id}{extension}"
    file_path = IMPORT_DIR / saved_name

    file_path.write_bytes(content)

    try:
        extracted_data = parse_import_file(file_path, extension)
    except Exception:
        raise HTTPException(
            status_code=422,
            detail="The file could not be read. Check its format and contents.",
        )

    return {
        "import_id": import_id,
        "original_filename": original_name,
        "saved_filename": saved_name,
        "file_size_bytes": len(content),
        "status": "extracted",
        "extracted_data": extracted_data,
    }
