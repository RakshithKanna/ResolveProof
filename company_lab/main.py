from fastapi import FastAPI

app = FastAPI(
    title="ResolveProof Company Lab",
    description="Local company environment for incident testing",
    version="0.1.0"
)


@app.get("/")
def home():
    return {
        "application": "Company Lab",
        "message": "Company application is running"
    }


@app.get("/health")
def health_check():
    return {
        "service": "company_lab",
        "status": "healthy"
    }