"""Writes docs/api-v2.md from the API's own definitions.

Run after changing a v2 endpoint: .venv\\Scripts\\python -m scripts.api_docs
Add --refresh-examples to also replace the examples with current responses.
"""

import argparse
import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.database.connection import get_engine, get_session
from app.database.models import SavedPick
from app.main import app
from app.routes.v2.examples import EXAMPLES_PATH

DOCS_PATH = Path(__file__).parent.parent / "docs" / "api-v2.md"

INTRO = """# API v2 guide

The version of the API made for frontends such as React and Next.js.

This file is generated. Don't edit it by hand: change the code, then run
`.venv\\Scripts\\python -m scripts.api_docs`. You can also try every endpoint at
http://127.0.0.1:8000/docs while the API is running.

## Conventions

- **One thing** comes back as `{"data": {...}}`.
- **Lists** come back as `{"data": [...], "meta": {...}}`. Use `page` and `pageSize`
  to move through them. `meta` has `totalItems` and `totalPages`.
- **Sorting** uses `sort=field`, or `sort=-field` for the reverse order.
- **Filters** combine: a result must match all of them.
- **Names** are camelCase.
- **Times** such as `startsAt` are in UTC and end in `Z`. `gameDate` is the match day in
  US Eastern time. Late games start on the next day in UTC, so group a schedule by
  `gameDate`, not by `startsAt`.
- **Rates and probabilities** run from 0 to 1. Multiply by 100 to show a percentage.
- **null** means not known or not yet. Fields are never left out.
- **Seasons** are chosen by the year they started: `season=2024` means 2024-25.
- **Match status** is `scheduled`, `live`, `finished`, `postponed`, `canceled` or `unknown`.
- **Stage** is `regular_season`, `cup`, `play_in` or `playoffs`. `cup` holds only cup games
  that don't count in the standings, such as the NBA Cup final.

## Errors

Every error has the same shape. Check `code` in your program and show `message` to people.
Unknown parameters are errors too, so typing mistakes don't go unnoticed.

```json
%ERROR%
```

| Status | `code` | Meaning |
|---|---|---|
| 404 | `not_found` | Nothing has this ID or address |
| 405 | `method_not_allowed` | For example, POST to an address that only supports GET |
| 422 | `invalid_parameter` | `fields` says which parameters are wrong and why |
| 500 | `internal_error` | A bug on our side |
| 503 | `service_unavailable` | The database is off, or no games are loaded |

## Calling it from a browser

Browsers only allow websites listed in `ALLOWED_ORIGINS`. `http://localhost:3000` and
`http://127.0.0.1:3000` work already. To allow others, add a line to `.env` and restart
the API. It replaces the default list, so include every address you need:

```
ALLOWED_ORIGINS=http://localhost:3000,https://your-site.example
```

```ts
const response = await fetch("http://127.0.0.1:8000/v2/home");
const body = await response.json();
if (!response.ok) throw new Error(body.error.message);
const { latestResults, upcomingMatches, standings } = body.data;
```

## What isn't available

Player stats use the player's own average as the line. Only best bets use sportsbook odds.
There are no endpoints for match events or full box scores yet.
Only the NBA is loaded.
"""

# What to request for each example, by route name.
EXAMPLE_REQUESTS = {
    "home": "/v2/home?resultsLimit=1&upcomingLimit=1",
    "matches": "/v2/matches?status=finished&sort=-startsAt&pageSize=1",
    "match": None,  # the next scheduled match
    "teams": "/v2/teams?pageSize=2",
    "team": "/v2/teams/12",
    "standings": "/v2/standings",
    "analytics": "/v2/analytics/teams",
    "matchup": "/v2/predictions/matchup?homeTeamId=12&awayTeamId=1",
    "model": "/v2/predictions/model",
    "upcoming": "/v2/predictions/upcoming?sort=-confidence&pageSize=1",
    "history": "/v2/predictions/history?pageSize=1",
    "performance": "/v2/predictions/performance",
    "playerStats": "/v2/predictions/player-stats?stat=points&sort=-projection&pageSize=1",
    "bestBets": "/v2/predictions/best-bets",
    "compareOdds": "/v2/predictions/best-bets/compare?pageSize=1",
    "statLine": None,  # the player in the example above
    "lineup": None,  # the next match
    "roster": None,  # the day of the next match
    "statsHistory": "/v2/predictions/player-stats/history?stat=rebounds&pageSize=1",
    "statsPerformance": "/v2/predictions/player-stats/performance",
}


def refresh_examples() -> None:
    client = TestClient(app)

    def get(url: str) -> dict[str, Any]:
        response = client.get(url)
        response.raise_for_status()
        return response.json()

    upcoming = get("/v2/home")["data"]["upcomingMatches"]
    player = get(EXAMPLE_REQUESTS["playerStats"])["data"][0]
    chosen = {
        "match": f"/v2/matches/{upcoming[0]['id']}",
        "lineup": f"/v2/predictions/player-stats/lineup?matchId={upcoming[0]['id']}",
        "roster": f"/v2/predictions/player-stats/roster?date={upcoming[0]['gameDate']}",
        "statLine": f"/v2/predictions/player-stats/line?stat=points&matchId={player['match']['id']}"
        f"&playerId={player['player']['id']}&line=25",
    }
    examples = {
        name: _shorten(get(url or chosen[name])) for name, url in EXAMPLE_REQUESTS.items()
    }
    examples |= _pick_examples(client, player)
    EXAMPLES_PATH.write_text(
        json.dumps(examples, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def _pick_examples(client: TestClient, player: dict[str, Any]) -> dict[str, Any]:
    """Save a pick to show the shape, then undo it all. Your own picks never end up in the
    examples, and nothing in the database changes."""
    with get_engine().connect() as connection, connection.begin() as transaction:
        session = Session(connection, join_transaction_mode="create_savepoint")
        app.dependency_overrides[get_session] = lambda: session
        try:
            session.execute(delete(SavedPick))
            new = {
                "matchId": player["match"]["id"],
                "playerId": player["player"]["id"],
                "stat": "points",
                "side": player["pick"],
                "line": player["line"],
                "americanOdds": -110,
            }
            saved = client.post("/v2/picks", json=new)
            saved.raise_for_status()
            return {
                "savedPick": saved.json(),
                "picks": client.get("/v2/picks").json(),
                "pickSummary": client.get("/v2/picks/summary").json(),
            }
        finally:
            app.dependency_overrides.clear()
            session.close()
            transaction.rollback()


def _shorten(value: Any) -> Any:
    """Keep two items of every list, which is enough to show the shape."""
    if isinstance(value, dict):
        return {key: _shorten(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_shorten(item) for item in value[:2]]
    return value


def render() -> str:
    spec = app.openapi()
    schemas = spec["components"]["schemas"]
    error = TestClient(app).get("/v2/matches?pageSize=500").json()
    parts = [INTRO.replace("%ERROR%", json.dumps(error, indent=2)), "## Endpoints\n"]
    used: list[str] = []

    endpoints = [
        (path, method, operation)
        for path, operations in spec["paths"].items()
        if path.startswith("/v2")
        for method, operation in operations.items()
    ]
    for path, method, operation in endpoints:
        parts.append(f"### {operation['summary']}\n\n`{method.upper()} {path}`\n")
        parts.append(operation["description"] + "\n")
        if operation.get("parameters"):
            parts.append(_parameter_table(operation["parameters"], schemas))
        if "requestBody" in operation:
            body = operation["requestBody"]["content"]["application/json"]["schema"]
            parts.append(f"**Send:** {_type(body, schemas)} as JSON\n")
            _collect(body, schemas, used)
        success = next(
            answer for status, answer in operation["responses"].items() if status[0] == "2"
        )
        if "content" not in success:
            parts.append("The answer is empty, with status 204.\n")
            continue
        success = success["content"]["application/json"]
        wrapper = schemas[_ref_name(success["schema"])]["properties"]
        parts.append(f"**`data`:** {_type(wrapper['data'], schemas)}\n")
        _collect(wrapper["data"], schemas, used)
        body = json.dumps(success["example"], indent=2)
        parts.append(
            "<details><summary>Example response (long lists shortened)</summary>\n\n"
            f"```json\n{body}\n```\n\n</details>\n"
        )

    parts.append("## Objects\n")
    for name in sorted({*used, "PageMeta"}):
        parts.append(_object_table(name, schemas))
    return "\n".join(parts)


def _parameter_table(parameters: list[dict], schemas: dict) -> str:
    rows = ["| Parameter | Type | Default | Notes |", "|---|---|---|---|"]
    for item in parameters:
        schema = item["schema"]
        if "anyOf" in schema:
            # Optional parameters are left out of the address, never sent as null.
            schema = schema["anyOf"][0] | {k: v for k, v in schema.items() if k != "anyOf"}
        default = schema.get("default")
        shown = "required" if item["required"] else f"`{default}`" if default is not None else ""
        note = item.get("description") or schema.get("description") or ""
        limits = [
            f"{label} {schema[key]}"
            for key, label in (("minimum", "min"), ("maximum", "max"))
            if key in schema
        ]
        note = " ".join(filter(None, [note, f"({', '.join(limits)})" if limits else ""]))
        rows.append(f"| `{item['name']}` | {_type(schema, schemas)} | {shown} | {note} |")
    return "\n".join(rows) + "\n"


def _object_table(name: str, schemas: dict) -> str:
    schema = schemas[name]
    lines = [f"### {name}\n"]
    if schema.get("description"):
        lines.append(" ".join(schema["description"].split()) + "\n")
    lines += ["| Field | Type | Meaning |", "|---|---|---|"]
    for field, value in schema["properties"].items():
        meaning = value.get("description", "")
        lines.append(f"| `{field}` | {_type(value, schemas)} | {meaning} |")
    return "\n".join(lines) + "\n"


def _type(schema: dict, schemas: dict) -> str:
    if "$ref" in schema:
        name = _ref_name(schema)
        if "enum" in schemas[name]:
            return _type(schemas[name], schemas)
        return f"[{name}](#{name.lower()})"
    if "anyOf" in schema:
        return " or ".join(_type(option, schemas) for option in schema["anyOf"])
    if "enum" in schema:
        return ", ".join(f"`{value}`" for value in schema["enum"])
    if schema.get("type") == "array":
        return f"list of {_type(schema['items'], schemas)}"
    if schema.get("format") in ("date", "date-time"):
        return {"date": "date", "date-time": "UTC time"}[schema["format"]]
    return {"integer": "whole number", "string": "text", "boolean": "true/false"}.get(
        schema.get("type", ""), schema.get("type", "any")
    )


def _collect(schema: dict, schemas: dict, used: list[str]) -> None:
    """Find every object a response contains."""
    if "$ref" in schema:
        name = _ref_name(schema)
        if name in used or "enum" in schemas[name]:
            return
        used.append(name)
        for value in schemas[name]["properties"].values():
            _collect(value, schemas, used)
    for option in schema.get("anyOf", []):
        _collect(option, schemas, used)
    if "items" in schema:
        _collect(schema["items"], schemas, used)


def _ref_name(schema: dict) -> str:
    return schema["$ref"].rsplit("/", 1)[-1]


def main() -> None:
    parser = argparse.ArgumentParser(description="Write docs/api-v2.md.")
    parser.add_argument("--refresh-examples", action="store_true")
    if parser.parse_args().refresh_examples:
        refresh_examples()
        print("Examples refreshed. Run again without --refresh-examples to use them.")
        return
    DOCS_PATH.write_text(render(), encoding="utf-8", newline="\n")
    print(f"Wrote {DOCS_PATH}")


if __name__ == "__main__":
    main()
