from fastapi import FastAPI

from helpdesk.routers.auth import router as auth_router
from helpdesk.routers.assets import router as assets_router
from helpdesk.routers.identities import router as identities_router
from helpdesk.routers.engineers import router as engineers_router
from helpdesk.routers.contracts import router as contracts_router
from helpdesk.routers.tickets import router as tickets_router
from helpdesk.routers.diagnostics import router as diagnostics_router
from helpdesk.routers.investigation import router as investigation_router
from helpdesk.routers.corrective_actions import router as corrective_actions_router
from helpdesk.routers.activity import router as activity_router
from helpdesk.routers.verification import router as verification_router
from helpdesk.routers.frontend import router as frontend_router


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
app.include_router(identities_router)
app.include_router(engineers_router)
app.include_router(contracts_router)
app.include_router(tickets_router)
app.include_router(diagnostics_router)
app.include_router(investigation_router)
app.include_router(corrective_actions_router)
app.include_router(activity_router)
app.include_router(verification_router)
app.include_router(frontend_router)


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
