"""Starts the API. Run it with: .venv\\Scripts\\python -m uvicorn app.main:app"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.routes.odds import router as odds_router

app = FastAPI(
    title="Probability API",
    description="Calculates betting odds and probabilities. It does not place bets.",
    version="0.1.0",
)
app.include_router(odds_router)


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
