from fastapi import FastAPI

from helpdesk.routers.auth import router as auth_router
from helpdesk.routers.assets import router as assets_router


app = FastAPI(
    title="ResolveProof",
    description=(
        "Smart IT Helpdesk Ticket Management System "
        "with Automated Resolution Verification"
    ),
    version="0.1.0"
)

app.include_router(auth_router)
app.include_router(assets_router)


@app.get("/")
def home():
    return {
        "application": "ResolveProof",
        "message": "ResolveProof is running"
    }


@app.get("/health")
def health_check():
    return {
        "service": "helpdesk",
        "status": "healthy"
    }