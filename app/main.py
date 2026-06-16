import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.v1.payments import router as payments_router

logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)

app = FastAPI(title="Payment Processing Service", version="1.0.0")

app.include_router(payments_router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(
        "Unhandled exception processing request: %s %s", request.method, request.url
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
