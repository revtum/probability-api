"""Starts the API. Run it with: .venv\\Scripts\\python -m uvicorn app.main:app"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.routes.nba import router as nba_router
from app.routes.odds import router as odds_router
from app.routes.predictions import router as predictions_router

logger = logging.getLogger("uvicorn.error")

app = FastAPI(
    title="Probability API",
    description="Betting odds math, NBA results and win probability estimates. It does not place bets.",
    version="0.1.0",
)
app.include_router(odds_router)
app.include_router(nba_router)
app.include_router(predictions_router)


@app.exception_handler(RequestValidationError)
async def explain_invalid_request(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    """Say what was wrong without repeating the submitted value.

    FastAPI normally repeats it, but values such as NaN cannot be written as
    JSON, so repeating them would crash the reply.
    """
    problems = [
        {"type": item["type"], "loc": item["loc"], "msg": item["msg"]}
        for item in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": problems})


@app.exception_handler(OperationalError)
async def explain_database_problem(
    request: Request, error: OperationalError
) -> JSONResponse:
    """Log the details for us, but don't send them to the caller."""
    logger.error("Database problem: %s", error.orig)
    return JSONResponse(
        status_code=503,
        content={"detail": "The database is not available. Is it running and set up?"},
    )
