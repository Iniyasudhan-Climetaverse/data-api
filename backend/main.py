"""
main.py - starts the server. It only wires things together:

    Settings (app/config.py)  ->  ApiContext  ->  router (app/api/routes.py)

Run:   python main.py            then open http://127.0.0.1:8000/docs
"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import ApiContext, build_router
from app.config import Settings
from app.core.errors import AppError


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the app. Tests pass their own Settings (with a temporary DATA_DIR)."""
    settings = settings or Settings()

    app = FastAPI(title="NORC DVC - Data Validation & Cleaning API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"],
    )

    # Our own errors (400 / 404 / 409) -> {"detail": "..."}
    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    # Bad request body or form (e.g. an unknown question type) -> 400 {"detail": "type: Input should be ..."}
    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        messages = []
        for err in exc.errors():
            field = ".".join(str(part) for part in err["loc"] if part not in ("body", "query", "path"))
            messages.append(f"{field}: {err['msg']}" if field else err["msg"])
        return JSONResponse(status_code=400, content={"detail": "; ".join(messages)})

    # Anything unexpected -> 500 without leaking internals
    @app.exception_handler(Exception)
    async def unexpected_error(_: Request, exc: Exception):
        return JSONResponse(status_code=500, content={"detail": f"Unexpected server error: {type(exc).__name__}"})

    app.include_router(build_router(ApiContext(settings)))
    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    s = Settings()
    uvicorn.run("main:app", host=s.host, port=s.port, reload=False)
