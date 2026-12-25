from fastapi import FastAPI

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
