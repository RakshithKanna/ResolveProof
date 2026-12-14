from fastapi import FastAPI

from company_lab.routers.auth import router as auth_router
from company_lab.routers.permissions import router as permissions_router
from company_lab.routers.resources import router as resources_router
from company_lab.routers.diagnostics import router as diagnostics_router


app = FastAPI(
    title="ResolveProof Company Lab",
    description="Local company environment for incident testing",
    version="0.1.0"
)

app.include_router(auth_router)
app.include_router(permissions_router)
app.include_router(resources_router)
app.include_router(diagnostics_router)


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