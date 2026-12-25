from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.core.database import engine, Base
from app.models import models

from app.customers.routes import router as customers_router
from app.customers.matching_routes import router as customer_matching_router
from app.transport_routes import router as transports_router
from app.imports.routes import router as imports_router
from app.imports.persistence import router as persistence_router
from app.classification.routes import router as classification_router
from app.groups.routes import router as groups_router
from app.validation.routes import router as validation_router
from app.financial.routes import router as financial_router
from app.reporting.report_routes import router as reports_router


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="LOGISTIK_AI",
    description="Transport management and financial analysis system",
    version="0.8.0",
)

app.include_router(customers_router)
app.include_router(customer_matching_router)
app.include_router(transports_router)
app.include_router(imports_router)
app.include_router(persistence_router)
app.include_router(classification_router)
app.include_router(groups_router)
app.include_router(validation_router)
app.include_router(financial_router)
app.include_router(reports_router)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"

app.mount(
    "/app",
    StaticFiles(directory=str(FRONTEND_DIR), html=True),
    name="frontend",
)


@app.get("/")
def root():
    return {
        "message": "Welcome to LOGISTIK_AI",
        "status": "running",
        "version": "0.8.0",
        "frontend": "/app/",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "application": "LOGISTIK_AI",
    }
