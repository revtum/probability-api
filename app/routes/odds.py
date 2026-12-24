"""Odds endpoints. They pass the work to app.calculations and round the results."""

from fractions import Fraction

from fastapi import APIRouter

from app.calculations.odds import (
    expected_value,
    implied_probability,
    remove_margin,
    to_american,
    to_fractional,
)
from app.schemas.odds import (
    ConvertResponse,
    ExpectedValueRequest,
    ExpectedValueResponse,
    FairOutcome,
    ImpliedProbabilityResponse,
    OddsRequest,
    RemoveMarginRequest,
    RemoveMarginResponse,
)

router = APIRouter(prefix="/v1/odds", tags=["odds"])


def _rounded(value: Fraction, places: int = 6) -> float:
    return float(round(value, places))


@router.post("/convert")
def convert(request: OddsRequest) -> ConvertResponse:
    """Convert odds to decimal, American and fractional."""
    decimal_odds = request.odds.to_decimal()
    return ConvertResponse(
        decimal=_rounded(decimal_odds),
        american=_rounded(to_american(decimal_odds), places=2),
        fractional=to_fractional(decimal_odds),
    )


@router.post("/implied-probability")
def get_implied_probability(request: OddsRequest) -> ImpliedProbabilityResponse:
    """Turn odds into the probability they imply, margin included."""
    probability = implied_probability(request.odds.to_decimal())
    return ImpliedProbabilityResponse(implied_probability=_rounded(probability))


@router.post("/remove-margin")
def get_fair_odds(request: RemoveMarginRequest) -> RemoveMarginResponse:
    """Remove the bookmaker's margin. Send every outcome in the market."""
    market = [odds.to_decimal() for odds in request.odds]
    result = remove_margin(market)
    return RemoveMarginResponse(
        margin=_rounded(result.margin),
        outcomes=[
            FairOutcome(
                implied_probability=_rounded(implied_probability(decimal_odds)),
                fair_probability=_rounded(fair_probability),
                fair_decimal_odds=_rounded(1 / fair_probability),
            )
            for decimal_odds, fair_probability in zip(
                market, result.fair_probabilities, strict=True
            )
        ],
    )


@router.post("/expected-value")
def get_expected_value(request: ExpectedValueRequest) -> ExpectedValueResponse:
    """Average profit or loss per bet, based on your own probability."""
    value = expected_value(
        request.probability, request.odds.to_decimal(), request.stake
    )
    return ExpectedValueResponse(expected_value=_rounded(value, places=4))
