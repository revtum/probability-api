"""Building blocks shared by every v2 response.

Python code uses names like home_team. to_camel turns them into homeTeam in the
JSON, which is what JavaScript and TypeScript code expects.
"""

import datetime as dt
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


def _as_utc(value: dt.datetime) -> dt.datetime:
    return value.replace(tzinfo=dt.UTC) if value.tzinfo is None else value.astimezone(dt.UTC)


UtcTime = Annotated[dt.datetime, AfterValidator(_as_utc)]


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)


class Item[T](ApiModel):
    """One thing."""

    data: T


class PageMeta(ApiModel):
    page: int
    page_size: int
    total_items: int = Field(description="Matching items across all pages.")
    total_pages: int


class ItemList[T](ApiModel):
    """One page of a list."""

    data: list[T]
    meta: PageMeta


class ErrorField(ApiModel):
    name: str = Field(description="The parameter that caused the problem.")
    message: str


class ErrorInfo(ApiModel):
    code: str = Field(
        description="Stable code to check in your program: invalid_parameter, not_found, "
        "method_not_allowed, service_unavailable or internal_error."
    )
    message: str = Field(description="Explanation for people. The wording may change.")
    fields: list[ErrorField] = Field(description="Empty unless parameters were invalid.")


class ErrorResponse(ApiModel):
    error: ErrorInfo


class MatchStatus(StrEnum):
    SCHEDULED = "scheduled"
    LIVE = "live"
    FINISHED = "finished"
    POSTPONED = "postponed"
    CANCELED = "canceled"
    UNKNOWN = "unknown"


class Stage(StrEnum):
    REGULAR_SEASON = "regular_season"
    CUP = "cup"
    PLAY_IN = "play_in"
    PLAYOFFS = "playoffs"


class Competition(ApiModel):
    id: str
    name: str


class Season(ApiModel):
    year: int = Field(description="The year it started. Use this in the season parameter.")
    label: str = Field(description='For display, such as "2024-25".')


class TeamRef(ApiModel):
    """The few details needed wherever a team is mentioned."""

    id: int
    name: str
    short_name: str
    abbreviation: str


class Record(ApiModel):
    wins: int
    losses: int
    games_played: int
    win_rate: float | None = Field(description="0 to 1. Null if no games were played.")


class WinsLosses(ApiModel):
    wins: int
    losses: int


class Streak(ApiModel):
    result: Literal["win", "loss"]
    length: int
