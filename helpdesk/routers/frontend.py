from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter(include_in_schema=False)
STATIC_ROOT = Path(__file__).resolve().parents[1] / "static" / "resolveproof"

SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; "
        "connect-src 'self'; img-src 'self'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    ),
}


def serve(name, media_type):
    return FileResponse(
        STATIC_ROOT / name,
        media_type=media_type,
        headers=SECURITY_HEADERS,
    )


@router.get("/app")
def frontend():
    return serve("index.html", "text/html")


@router.get("/app/assets/app.css")
def stylesheet():
    return serve("app.css", "text/css")


@router.get("/app/assets/app.js")
def javascript():
    return serve("app.js", "text/javascript")


@router.get("/favicon.ico")
@router.get("/app/assets/mark.svg")
def favicon():
    return serve("mark.svg", "image/svg+xml")
