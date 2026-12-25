"""Adds example responses to the documentation at /docs and in docs/api-v2.md.

examples.json holds real responses, with long lists shortened. Refresh it with:
.venv\\Scripts\\python -m scripts.api_docs --refresh-examples
"""

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI

EXAMPLES_PATH = Path(__file__).with_name("examples.json")

# Which example belongs to which endpoint.
EXAMPLE_NAMES = {
    "/v2/home": "home",
    "/v2/matches": "matches",
    "/v2/matches/{matchId}": "match",
    "/v2/teams": "teams",
    "/v2/teams/{teamId}": "team",
    "/v2/standings": "standings",
    "/v2/analytics/teams": "analytics",
    "/v2/predictions/matchup": "matchup",
    "/v2/predictions/model": "model",
    "/v2/predictions/upcoming": "upcoming",
    "/v2/predictions/history": "history",
    "/v2/predictions/performance": "performance",
    "/v2/predictions/player-stats": "playerStats",
    "/v2/predictions/best-bets": "bestBets",
    "/v2/predictions/best-bets/compare": "compareOdds",
    "/v2/predictions/player-stats/line": "statLine",
    "/v2/predictions/player-stats/lineup": "lineup",
    "/v2/predictions/player-stats/roster": "roster",
    "/v2/predictions/player-stats/history": "statsHistory",
    "/v2/picks": "picks",
    "/v2/picks/summary": "pickSummary",
    "/v2/predictions/player-stats/performance": "statsPerformance",
}

# The answer to POST requests.
POST_EXAMPLE_NAMES = {"/v2/picks": "savedPick"}


def add_examples(app: FastAPI) -> None:
    """Add the examples after FastAPI has built its documentation.

    Giving them to FastAPI directly would drop every field that is null, which would
    make it look as if those fields can be missing.
    """
    build = app.openapi

    def openapi() -> dict[str, Any]:
        spec = build()
        examples = json.loads(EXAMPLES_PATH.read_text(encoding="utf-8"))
        for method, status, names in (
            ("get", "200", EXAMPLE_NAMES),
            ("post", "201", POST_EXAMPLE_NAMES),
        ):
            for path, name in names.items():
                success = spec["paths"][path][method]["responses"][status]
                success["content"]["application/json"]["example"] = examples[name]
        return spec

    app.openapi = openapi
