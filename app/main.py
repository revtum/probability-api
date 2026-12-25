"""Starts the API. Run it with: .venv\\Scripts\\python -m uvicorn app.main:app"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import WebSettings
from app.errors import add_error_handlers
from app.routes.nba import router as nba_router
from app.routes.odds import router as odds_router
from app.routes.predictions import router as predictions_router
from app.routes.v2 import router as v2_router
from app.routes.v2.examples import add_examples
from app.website import add_website

app = FastAPI(
    title="Probability API",
    description="Betting odds math, NBA results and win probability estimates. "
    "It does not place bets. Frontends should use the v2 endpoints.",
    version="0.2.0",
)
# Browsers only let a website read these responses if its address is listed here.
app.add_middleware(
    CORSMiddleware,
    allow_origins=WebSettings().origin_list,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)
add_error_handlers(app)
app.include_router(v2_router)
app.include_router(odds_router)
app.include_router(nba_router)
app.include_router(predictions_router)
add_examples(app)
add_website(app)
