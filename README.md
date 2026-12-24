# Probability API

A Python API that calculates betting odds and probabilities. It does not place
bets or handle money.

Phase 1, odds math, is built. Sports data and predictions are planned, not built.

## Set up

You need Python 3.15. In PowerShell, from this folder:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

`requirements.txt` lists what the API needs to run. `requirements-dev.txt` adds
the test tools.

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

## Endpoints

Odds are always sent as a format and a value. The value is a number for
`decimal` and `american`, and text such as `"5/2"` for `fractional`.

| Endpoint | Request body | Response |
|---|---|---|
| `POST /v1/odds/convert` | `{"odds": {"format": "american", "value": -110}}` | `{"decimal": 1.909091, "american": -110.0, "fractional": "10/11"}` |
| `POST /v1/odds/implied-probability` | `{"odds": {"format": "decimal", "value": 2.5}}` | `{"implied_probability": 0.4}` |
| `POST /v1/odds/remove-margin` | `{"odds": [{"format": "american", "value": -110}, {"format": "american", "value": -110}]}` | The margin, plus the fair probability and fair odds of each outcome |
| `POST /v1/odds/expected-value` | `{"odds": {"format": "decimal", "value": 2.1}, "probability": 0.5, "stake": 10}` | `{"expected_value": 0.5}` |

Impossible input, such as decimal odds of 1, returns a 422 error saying why.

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

## Layout

- `app/calculations`: the math, with no web code
- `app/schemas`: the shape and rules of the JSON
- `app/routes`: the endpoints
- `app/main.py`: starts the app
- `tests`: known inputs with hand-checked answers
