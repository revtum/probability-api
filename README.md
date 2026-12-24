# Probability API

A Python API that calculates betting odds and probabilities. It does not place
bets or handle money.

Built so far: odds math (phase 1) and NBA teams and results (phase 2).
Predictions (phase 3) are planned, not built.

## Set up

You need Python 3.15. In PowerShell, from this folder:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

`requirements.txt` lists what the API needs to run. `requirements-dev.txt` adds
the test tools.

### NBA data

The odds endpoints work without this part. The NBA endpoints need a database.

1. Install WSL (`wsl --install` in PowerShell as administrator, then restart) and
   open Docker Desktop.
2. If there is no `.env` file, copy `.env.example` to `.env` and choose a
   database password.
3. Get a free key from https://app.balldontlie.io and put it in `.env` after
   `BALLDONTLIE_API_KEY=`. Git ignores `.env`, so the key stays on your computer.
4. Start the database:

   ```powershell
   docker compose up -d --wait
   ```

5. Create the tables:

   ```powershell
   .venv\Scripts\python -m alembic upgrade head
   ```

6. Load the last five finished seasons. The free plan allows 5 requests a minute,
   so this takes about 15 to 20 minutes:

   ```powershell
   .venv\Scripts\python -m app.sync.nba
   ```

To load particular seasons, add the years they started, such as `2024` for
2024-25. Loading a season again updates it without creating duplicates.
`docker compose stop` stops the database and keeps its data.

## Run

```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs to try every endpoint in the browser. Press
Ctrl+C in the terminal to stop the server.

## Test

```powershell
.venv\Scripts\python -m pytest
```

The tests don't need Docker, the internet or an API key. Database tests use a
temporary SQLite database. To run them on PostgreSQL, which the real API uses:

```powershell
docker compose exec database createdb -U probability probability_test
$env:TEST_DATABASE_URL = "postgresql+psycopg://probability:YOUR_PASSWORD@127.0.0.1:5432/probability_test"
.venv\Scripts\python -m pytest
```

## Endpoints

Odds are always sent as a format and a value. The value is a number for
`decimal` and `american`, and text such as `"5/2"` for `fractional`.

| Endpoint | Request body | Response |
|---|---|---|
| `POST /v1/odds/convert` | `{"odds": {"format": "american", "value": -110}}` | `{"decimal": 1.909091, "american": -110.0, "fractional": "10/11"}` |
| `POST /v1/odds/implied-probability` | `{"odds": {"format": "decimal", "value": 2.5}}` | `{"implied_probability": 0.4}` |
| `POST /v1/odds/remove-margin` | `{"odds": [{"format": "american", "value": -110}, {"format": "american", "value": -110}]}` | The margin, plus the fair probability and fair odds of each outcome |
| `POST /v1/odds/expected-value` | `{"odds": {"format": "decimal", "value": 2.1}, "probability": 0.5, "stake": 10}` | `{"expected_value": 0.5}` |

| `GET /v1/nba/teams` | None | Every team in the loaded games |
| `GET /v1/nba/games` | None. Optional filters: `season`, `season_type`, `date`, `team_id`, `limit`, `offset` | The total and one page of games |
| `GET /v1/nba/teams/{team_id}/record?season=2024` | None | Wins, losses, games played and win percentage |

Impossible input, such as decimal odds of 1, returns a 422 error saying why.

A season is named by the year it started: 2024 means 2024-25. Season types are
`regular`, `cup`, `playin` and `playoffs`. `cup` holds NBA Cup games that don't
count toward the regular season, such as the final. Preseason is not loaded.

## Good to know

- Probabilities run from 0 to 1, so 0.4 means 40%.
- Odds must be between 1.0001 and 1,000,000 when written as decimal odds.
- Fractional results are the closest fraction with a denominator up to 100, so
  some are approximate. Profits below 1/100 are returned as `1/n`.
- Margin removal is proportional: each implied probability is divided by their
  total. It is simple, but tends to overrate longshots.
- `remove-margin` needs every outcome in the market. If one is missing, the
  results are wrong. A negative margin can be a sign of this.
- Expected value is only as good as the probability you supply.
- NBA data comes from BALLDONTLIE, which doesn't guarantee its accuracy. Scores
  appear only once a game is final. Finished games with impossible scores are
  skipped, and the load command lists them.
- NBA data is only as recent as your last load.

## Layout

- `app/calculations`: the math, with no web code
- `app/providers`: gets data from BALLDONTLIE
- `app/database`: tables, connection and queries
- `app/sync`: the command that loads seasons
- `app/config.py`: reads settings from `.env`
- `migrations`: creates and changes database tables
- `app/schemas`: the shape and rules of the JSON
- `app/routes`: the endpoints
- `app/main.py`: starts the app
- `tests`: known inputs with hand-checked answers
