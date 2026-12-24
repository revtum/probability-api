"""v2 homepage response."""

from pydantic import Field

from app.schemas.v2.common import ApiModel, Season, UtcTime
from app.schemas.v2.matches import MatchSummary, PredictedMatch
from app.schemas.v2.predictions import Basis
from app.schemas.v2.teams import ConferenceStandings


class HomePage(ApiModel):
    season: Season
    data_updated_at: UtcTime = Field(description="When results were last loaded.")
    latest_results: list[MatchSummary] = Field(description="Newest first.")
    upcoming_matches: list[PredictedMatch] = Field(description="Soonest first.")
    prediction_basis: Basis
    standings: list[ConferenceStandings]
