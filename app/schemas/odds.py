"""The shape of the JSON that goes in and out of the odds endpoints.

Pydantic checks every request against these classes before a route runs. If
something is wrong, the caller gets a 422 error that explains the problem.
"""

from fractions import Fraction
from typing import Self

from pydantic import BaseModel, Field, model_validator

from app.calculations.odds import OddsFormat, to_decimal


class Odds(BaseModel):
    format: OddsFormat
    value: float | str = Field(
        description='A number for decimal and american odds, or text such as "5/2" '
        "for fractional odds.",
        examples=[-110],
    )

    @model_validator(mode="after")
    def check_odds_are_possible(self) -> Self:
        self.to_decimal()
        return self

    def to_decimal(self) -> Fraction:
        return to_decimal(self.format, self.value)


class OddsRequest(BaseModel):
    odds: Odds


class ConvertResponse(BaseModel):
    decimal: float
    american: float
    fractional: str


class ImpliedProbabilityResponse(BaseModel):
    implied_probability: float


class RemoveMarginRequest(BaseModel):
    odds: list[Odds] = Field(
        min_length=2,
        max_length=1000,
        description="The odds of every possible outcome in one market.",
    )


class FairOutcome(BaseModel):
    implied_probability: float
    fair_probability: float
    fair_decimal_odds: float


class RemoveMarginResponse(BaseModel):
    margin: float = Field(description="0.05 means a 5% margin.")
    outcomes: list[FairOutcome] = Field(description="In the order they were sent.")


class ExpectedValueRequest(BaseModel):
    odds: Odds
    probability: float = Field(
        ge=0, le=1, description="Your own estimate of the chance of winning, 0 to 1."
    )
    stake: float = Field(gt=0, le=1_000_000_000)


class ExpectedValueResponse(BaseModel):
    expected_value: float = Field(
        description="Average profit per bet if the probability is right. "
        "Negative means a loss. It is an estimate, not a guarantee."
    )
