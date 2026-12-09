from fastapi import FastAPI

app = FastAPI(
    title="ResolveProof",
    description="IT Helpdesk with Automated Resolution Verification",
    version="0.1.0"
)


@app.get("/")
def home():
    return {
        "application": "ResolveProof",
        "message": "Welcome to ResolveProof"
    }


@app.get("/health")
def health_check():
    return {
        "service": "helpdesk",
        "status": "healthy"
    }