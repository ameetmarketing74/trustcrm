"""The FastAPI app. Run from backend/: uvicorn app.main:app --reload"""

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from app.config import ADMIN_DIR, get_settings
from app.deps import LoginRequired
from app.routers import admin_pages, auth, imports, public_api, settings
from app.templating import templates

get_settings()  # Stop at start-up, with a clear message, if a setting is missing.

app = FastAPI(title="One CRM", docs_url=None, redoc_url=None, openapi_url=None)

CONTENT_SECURITY_POLICY = "; ".join(
    [
        "default-src 'self'",
        "style-src 'self' https://fonts.googleapis.com",
        "font-src https://fonts.gstatic.com",
        "form-action 'self'",
        "frame-ancestors 'none'",
        "base-uri 'none'",
        "object-src 'none'",
    ]
)


@app.middleware("http")
async def security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    if get_settings().secure_cookies:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if not request.url.path.startswith("/static/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.exception_handler(LoginRequired)
def to_login(request: Request, exc: LoginRequired) -> Response:
    return RedirectResponse("/login", 303)


@app.exception_handler(HTTPException)
def error_page(request: Request, exc: HTTPException) -> Response:
    if request.url.path.startswith("/api/"):
        return JSONResponse({"error": exc.detail}, exc.status_code, exc.headers)
    return templates.TemplateResponse(
        request, "error.html", {"message": exc.detail}, status_code=exc.status_code
    )


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """Says the app is up. Skips the database, so checks don't keep Neon awake."""
    return {"status": "ok"}


app.mount("/static", StaticFiles(directory=ADMIN_DIR / "static"), name="static")
app.include_router(auth.router)
app.include_router(public_api.router)
app.include_router(settings.router)
app.include_router(imports.router)
app.include_router(admin_pages.router)  # Last: it has a catch-all for unbuilt sections.
