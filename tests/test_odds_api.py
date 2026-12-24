"""Tests that call the endpoints the way a real client would."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

MINUS_110 = {"format": "american", "value": -110}


def test_convert_returns_all_three_formats():
    response = client.post("/v1/odds/convert", json={"odds": MINUS_110})

    assert response.status_code == 200
    assert response.json() == {
        "decimal": 1.909091,
        "american": -110.0,
        "fractional": "10/11",
    }


def test_convert_accepts_fractional_text():
    body = {"odds": {"format": "fractional", "value": "5/2"}}

    response = client.post("/v1/odds/convert", json=body)

    assert response.status_code == 200
    assert response.json() == {
        "decimal": 3.5,
        "american": 250.0,
        "fractional": "5/2",
    }


def test_implied_probability():
    body = {"odds": {"format": "decimal", "value": 2.5}}

    response = client.post("/v1/odds/implied-probability", json=body)

    assert response.status_code == 200
    assert response.json() == {"implied_probability": 0.4}


def test_remove_margin_keeps_outcome_order():
    body = {
        "odds": [
            {"format": "decimal", "value": 1.6},
            {"format": "decimal", "value": 4},
            {"format": "decimal", "value": 5},
        ]
    }

    response = client.post("/v1/odds/remove-margin", json=body)

    assert response.status_code == 200
    assert response.json() == {
        "margin": 0.075,
        "outcomes": [
            {
                "implied_probability": 0.625,
                "fair_probability": 0.581395,
                "fair_decimal_odds": 1.72,
            },
            {
                "implied_probability": 0.25,
                "fair_probability": 0.232558,
                "fair_decimal_odds": 4.3,
            },
            {
                "implied_probability": 0.2,
                "fair_probability": 0.186047,
                "fair_decimal_odds": 5.375,
            },
        ],
    }


def test_expected_value():
    body = {
        "odds": {"format": "decimal", "value": 2.1},
        "probability": 0.5,
        "stake": 10,
    }

    response = client.post("/v1/odds/expected-value", json=body)

    assert response.status_code == 200
    assert response.json() == {"expected_value": 0.5}


@pytest.mark.parametrize(
    "odds",
    [
        {"format": "decimal", "value": 1},
        {"format": "american", "value": 50},
        {"format": "fractional", "value": "5/0"},
        {"format": "roman", "value": 2},
        {"format": "decimal"},
    ],
)
def test_bad_odds_return_422(odds):
    response = client.post("/v1/odds/convert", json={"odds": odds})

    assert response.status_code == 422


def test_error_message_explains_the_problem():
    body = {"odds": {"format": "american", "value": 50}}

    response = client.post("/v1/odds/convert", json=body)

    assert "-100 or lower, or 100 or higher" in response.json()["detail"][0]["msg"]


@pytest.mark.parametrize("number", ["NaN", "Infinity", "1e999"])
def test_non_finite_numbers_return_422(number):
    raw_body = '{"odds": {"format": "decimal", "value": ' + number + "}}"

    response = client.post(
        "/v1/odds/convert",
        content=raw_body,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422


def test_remove_margin_with_one_outcome_returns_422():
    response = client.post("/v1/odds/remove-margin", json={"odds": [MINUS_110]})

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("probability", "stake"), [(1.5, 10), (-0.1, 10), (0.5, 0), (0.5, 1e308)]
)
def test_expected_value_with_bad_numbers_returns_422(probability, stake):
    body = {"odds": MINUS_110, "probability": probability, "stake": stake}

    response = client.post("/v1/odds/expected-value", json=body)

    assert response.status_code == 422
