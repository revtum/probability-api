"""Presents teams, standings and team analytics."""

from collections import defaultdict

from app.calculations.team_stats import (
    GameResult,
    TeamGame,
    TeamStats,
    games_behind,
    results_by_team,
    summarize,
)
from app.database.models import Game, Team
from app.predictions.service import CurrentModel
from app.presentation.common import (
    COMPETITION,
    SPORT,
    present_record,
    present_season,
    present_streak,
    rounded,
    team_ref,
    wins_losses,
)
from app.presentation.matches import present_form_game, present_match
from app.schemas.v2.common import Stage
from app.schemas.v2.teams import (
    AnalyticsReport,
    ConferenceStandings,
    LeagueSummary,
    Scoring,
    StandingRow,
    TeamAnalytics,
    TeamProfile,
    TeamOverview,
)


def present_team(team: Team) -> TeamOverview:
    return TeamOverview(
        **team_ref(team).model_dump(),
        city=team.city,
        conference=team.conference,
        division=team.division,
    )


def present_team_profile(
    team: Team,
    season: int,
    games: list[TeamGame],
    recent_games: list[Game],
    next_game: Game | None,
    current: CurrentModel,
) -> TeamProfile:
    stats = summarize(games)
    return TeamProfile(
        **present_team(team).model_dump(),
        sport=SPORT,
        competition=COMPETITION,
        season=present_season(season),
        record=present_record(stats.overall),
        home_record=present_record(stats.home),
        away_record=present_record(stats.away),
        scoring=Scoring(
            points_per_game=rounded(stats.points_per_game),
            points_allowed_per_game=rounded(stats.points_allowed_per_game),
            average_point_difference=rounded(stats.point_difference),
        ),
        streak=present_streak(stats.streak),
        current_rating=round(current.model.rating(team.id), 1),
        recent_form=[present_form_game(game, team.id) for game in recent_games],
        next_match=present_match(next_game) if next_game else None,
    )


def present_standings(
    teams: list[Team], results: list[GameResult]
) -> list[ConferenceStandings]:
    """Sort by win rate, then point difference. The NBA's tiebreakers are more complex,
    so teams with equal records can be in a different order from the official table."""
    stats = {team_id: summarize(games) for team_id, games in results_by_team(results).items()}
    conferences: dict[str | None, list[Team]] = defaultdict(list)
    for team in teams:
        if team.id in stats:
            conferences[team.conference].append(team)

    standings = []
    for name, members in sorted(conferences.items(), key=lambda item: item[0] or "~"):
        members.sort(
            key=lambda team: (
                -stats[team.id].overall.win_percentage,
                -stats[team.id].point_difference,
                team.full_name,
            )
        )
        leader = stats[members[0].id].overall
        rows = [
            _standing_row(rank, team, stats[team.id], games_behind(leader, stats[team.id].overall))
            for rank, team in enumerate(members, start=1)
        ]
        standings.append(ConferenceStandings(name=name, teams=rows))
    return standings


def _standing_row(rank: int, team: Team, stats: TeamStats, behind: float) -> StandingRow:
    return StandingRow(
        rank=rank,
        team=team_ref(team),
        wins=stats.overall.wins,
        losses=stats.overall.losses,
        win_rate=rounded(stats.overall.win_percentage, 4),
        games_behind=behind,
        last_ten=wins_losses(stats.last_ten),
        streak=present_streak(stats.streak),
        average_point_difference=rounded(stats.point_difference),
    )


def present_analytics(
    teams: list[Team],
    results: list[GameResult],
    season: int,
    stage: Stage,
    current: CurrentModel,
    sort: str,
) -> AnalyticsReport:
    """sort is a field name such as "winRate", with "-" in front for highest first."""
    games = results_by_team(results)
    rows = [_analytics_row(team, games[team.id], current) for team in teams if team.id in games]
    values = {
        "winRate": lambda row: row.record.win_rate,
        "pointsPerGame": lambda row: row.points_per_game,
        "pointsAllowedPerGame": lambda row: row.points_allowed_per_game,
        "averagePointDifference": lambda row: row.average_point_difference,
        "currentRating": lambda row: row.current_rating,
    }
    # Python keeps the order of equal rows, so ties stay alphabetical.
    rows.sort(key=values[sort.removeprefix("-")], reverse=sort.startswith("-"))

    count = len(results)
    points = sum(game.home_score + game.away_score for game in results)
    home_wins = sum(game.home_score > game.away_score for game in results)
    return AnalyticsReport(
        season=present_season(season),
        stage=stage,
        league=LeagueSummary(
            games_played=count,
            points_per_team_per_game=round(points / (2 * count), 1) if count else None,
            home_win_rate=round(home_wins / count, 4) if count else None,
        ),
        teams=rows,
    )


def _analytics_row(team: Team, games: list[TeamGame], current: CurrentModel) -> TeamAnalytics:
    stats = summarize(games)
    return TeamAnalytics(
        team=team_ref(team),
        conference=team.conference,
        record=present_record(stats.overall),
        points_per_game=rounded(stats.points_per_game),
        points_allowed_per_game=rounded(stats.points_allowed_per_game),
        average_point_difference=rounded(stats.point_difference),
        home_win_rate=rounded(stats.home.win_percentage, 4),
        away_win_rate=rounded(stats.away.win_percentage, 4),
        last_ten=wins_losses(stats.last_ten),
        streak=present_streak(stats.streak),
        current_rating=round(current.model.rating(team.id), 1),
    )
