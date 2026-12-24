"""Projects every player's points for upcoming games, and for past games so the
projections can be checked."""

import datetime as dt

from app.calculations.lineups import LineupGame, LineupTracker
from app.calculations.points import PointsModel, Projection, line_chances, starting_line

# Earlier seasons were used to choose the settings, so checking them wouldn't be fair.
FIRST_CHECKED_SEASON = 2025
# Injuries make later games guesswork.
DAYS_AHEAD = 14


def project_points(
    finished: list[LineupGame],
    scores: dict[int, tuple[int, int]],
    upcoming: list[LineupGame],
    out_by_date: dict[dt.date, set[int]],
    tracker: LineupTracker,
) -> list[dict]:
    """Return rows for the points_projections table. Games must be in date order, and the
    tracker must have seen every finished game."""
    model = PointsModel()
    rows = []
    for game in finished:
        model.begin_season(game.season)
        if game.season >= FIRST_CHECKED_SEASON:
            for team_id, opponent_id, lines in (
                (game.home_team_id, game.away_team_id, game.home_players),
                (game.away_team_id, game.home_team_id, game.away_players),
            ):
                players = [line.player_id for line in lines]
                rows += _project_team(model, game, team_id, opponent_id, players)
        home_score, away_score = scores[game.game_id]
        model.learn(
            game.season,
            game.home_team_id,
            game.home_players,
            home_score,
            game.away_team_id,
            game.away_players,
            away_score,
        )

    if not finished or not upcoming:
        return rows
    last_day = upcoming[0].date + dt.timedelta(days=DAYS_AHEAD)
    for game in upcoming:
        # Nobody has played yet in a new season, so there is nothing to go on.
        if game.season != finished[-1].season or game.date > last_day:
            break
        for team_id, opponent_id in (
            (game.home_team_id, game.away_team_id),
            (game.away_team_id, game.home_team_id),
        ):
            players = tracker.expected_players(team_id, out_by_date.get(game.date))
            # A traded player is only expected at their newest team.
            players = [item for item in players if tracker.team_of.get(item) == team_id]
            rows += _project_team(model, game, team_id, opponent_id, players)
    return rows


def _project_team(
    model: PointsModel, game: LineupGame, team_id: int, opponent_id: int, players: list[int]
) -> list[dict]:
    is_home = team_id == game.home_team_id
    projections = (
        (player_id, model.project(player_id, team_id, opponent_id, is_home))
        for player_id in players
    )
    return [
        _row(game, team_id, player_id, projection)
        for player_id, projection in projections
        if projection is not None
    ]


def _row(game: LineupGame, team_id: int, player_id: int, projection: Projection) -> dict:
    line = starting_line(projection.season_average)
    return {
        "game_id": game.game_id,
        "team_id": team_id,
        "player_id": player_id,
        "projected_points": projection.points,
        "season_average": projection.season_average,
        "season_games": projection.games_played,
        "line": line,
        "over_probability": line_chances(projection.points, line).over,
    }
