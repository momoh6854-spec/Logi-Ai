from fastapi import FastAPI

from app.core.database import engine, Base
from app.models import models

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="LOGISTIK_AI",
    description="Transport management and financial analysis system",
    version="0.1.0",
)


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
