from fastapi import FastAPI

from app.core.database import engine, Base
from app.models import models
from app.customers.routes import router as customers_router
from app.transport_routes import router as transports_router
from app.imports.routes import router as imports_router
from app.classification.routes import router as classification_router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="LOGISTIK_AI",
    description="Transport management and financial analysis system",
    version="0.1.0",
)

app.include_router(customers_router)
app.include_router(transports_router)
app.include_router(imports_router)
app.include_router(classification_router)


@app.get("/")
def root():
    return {
        "application": "LOGISTIK_AI",
        "status": "running",
        "version": "0.1.0",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}
