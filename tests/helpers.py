"""Builders for made-up teams and games. None of this is real NBA data."""

from datetime import date

from app.providers.base import GameData, SeasonData, SeasonType, TeamData


def team(provider_id, abbreviation):
    return TeamData(
        provider_id=provider_id,
        full_name=f"Test {abbreviation}",
        city="Test",
        name=abbreviation,
        abbreviation=abbreviation,
        conference="East",
        division=None,
    )


AAA = team("1", "AAA")
BBB = team("2", "BBB")
CCC = team("3", "CCC")


def game(provider_id, home=AAA, away=BBB, home_score=110, away_score=100, **changes):
    values = {
        "provider_id": provider_id,
        "season": 2024,
        "season_type": SeasonType.REGULAR,
        "date": date(2025, 1, 5),
        "start_time": None,
        "status": "final",
        "home_team": home,
        "away_team": away,
        "home_score": home_score,
        "away_score": away_score,
    }
    return GameData(**(values | changes))


class FakeProvider:
    name = "fake"

    def __init__(self, games, skipped_ids=()):
        self.data = SeasonData(games=list(games), skipped_ids=list(skipped_ids))

    def fetch_season(self, season):
        return self.data
