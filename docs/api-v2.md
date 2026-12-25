# API v2 guide

The version of the API made for frontends such as React and Next.js.

This file is generated. Don't edit it by hand: change the code, then run
`.venv\Scripts\python -m scripts.api_docs`. You can also try every endpoint at
http://127.0.0.1:8000/docs while the API is running.

## Conventions

- **One thing** comes back as `{"data": {...}}`.
- **Lists** come back as `{"data": [...], "meta": {...}}`. Use `page` and `pageSize`
  to move through them. `meta` has `totalItems` and `totalPages`.
- **Sorting** uses `sort=field`, or `sort=-field` for the reverse order.
- **Filters** combine: a result must match all of them.
- **Names** are camelCase.
- **Times** such as `startsAt` are in UTC and end in `Z`. `gameDate` is the match day in
  US Eastern time. Late games start on the next day in UTC, so group a schedule by
  `gameDate`, not by `startsAt`.
- **Rates and probabilities** run from 0 to 1. Multiply by 100 to show a percentage.
- **null** means not known or not yet. Fields are never left out.
- **Seasons** are chosen by the year they started: `season=2024` means 2024-25.
- **Match status** is `scheduled`, `live`, `finished`, `postponed`, `canceled` or `unknown`.
- **Stage** is `regular_season`, `cup`, `play_in` or `playoffs`. `cup` holds only cup games
  that don't count in the standings, such as the NBA Cup final.

## Errors

Every error has the same shape. Check `code` in your program and show `message` to people.
Unknown parameters are errors too, so typing mistakes don't go unnoticed.

```json
{
  "error": {
    "code": "invalid_parameter",
    "message": "Some values in the request are not valid",
    "fields": [
      {
        "name": "pageSize",
        "message": "Input should be less than or equal to 100"
      }
    ]
  }
}
```

| Status | `code` | Meaning |
|---|---|---|
| 404 | `not_found` | Nothing has this ID or address |
| 405 | `method_not_allowed` | For example, POST to an address that only supports GET |
| 422 | `invalid_parameter` | `fields` says which parameters are wrong and why |
| 500 | `internal_error` | A bug on our side |
| 503 | `service_unavailable` | The database is off, or no games are loaded |

## Calling it from a browser

Browsers only allow websites listed in `ALLOWED_ORIGINS`. `http://localhost:3000` and
`http://127.0.0.1:3000` work already. To allow others, add a line to `.env` and restart
the API. It replaces the default list, so include every address you need:

```
ALLOWED_ORIGINS=http://localhost:3000,https://your-site.example
```

```ts
const response = await fetch("http://127.0.0.1:8000/v2/home");
const body = await response.json();
if (!response.ok) throw new Error(body.error.message);
const { latestResults, upcomingMatches, standings } = body.data;
```

## What isn't available

Player stats use the player's own average as the line. Only best bets use sportsbook odds.
There are no endpoints for match events or full box scores yet.
Only the NBA is loaded.

## Endpoints

### Get the homepage

`GET /v2/home`

Latest results, upcoming matches with predictions, and standings in one request.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `resultsLimit` | whole number | `10` | (min 1, max 20) |
| `upcomingLimit` | whole number | `10` | (min 1, max 20) |

**`data`:** [HomePage](#homepage)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "season": {
      "year": 2026,
      "label": "2026-27"
    },
    "dataUpdatedAt": "2026-12-25T01:05:40.407012Z",
    "latestResults": [
      {
        "id": 7057,
        "sport": "basketball",
        "competition": {
          "id": "nba",
          "name": "NBA"
        },
        "season": {
          "year": 2026,
          "label": "2026-27"
        },
        "stage": "regular_season",
        "status": "finished",
        "gameDate": "2026-12-23",
        "startsAt": "2026-12-24T03:30:00Z",
        "home": {
          "id": 27,
          "name": "LA Clippers",
          "shortName": "Clippers",
          "abbreviation": "LAC",
          "score": 114
        },
        "away": {
          "id": 2,
          "name": "Golden State Warriors",
          "shortName": "Warriors",
          "abbreviation": "GSW",
          "score": 109
        },
        "winner": "home"
      }
    ],
    "upcomingMatches": [
      {
        "id": 7058,
        "sport": "basketball",
        "competition": {
          "id": "nba",
          "name": "NBA"
        },
        "season": {
          "year": 2026,
          "label": "2026-27"
        },
        "stage": "regular_season",
        "status": "scheduled",
        "gameDate": "2026-12-25",
        "startsAt": "2026-12-25T17:00:00Z",
        "home": {
          "id": 11,
          "name": "New York Knicks",
          "shortName": "Knicks",
          "abbreviation": "NYK",
          "score": null
        },
        "away": {
          "id": 19,
          "name": "San Antonio Spurs",
          "shortName": "Spurs",
          "abbreviation": "SAS",
          "score": null
        },
        "winner": null,
        "prediction": {
          "pick": "away",
          "confidence": 0.573,
          "homeWinProbability": 0.427,
          "awayWinProbability": 0.573,
          "homeFairDecimalOdds": 2.342,
          "awayFairDecimalOdds": 1.745,
          "homeFairAmericanOdds": 134,
          "awayFairAmericanOdds": -134,
          "homeRating": 1570.8,
          "awayRating": 1637.5,
          "homeGamesUsed": 502,
          "awayGamesUsed": 468
        },
        "absences": {
          "home": [
            {
              "playerName": "Mohamed Diawara",
              "status": "out",
              "reason": "Calf",
              "usualMinutes": 9.7,
              "reportDate": "2026-12-24"
            }
          ],
          "away": [
            {
              "playerName": "De'Aaron Fox",
              "status": "out",
              "reason": "Hamstring",
              "usualMinutes": 33.5,
              "reportDate": "2026-12-24"
            },
            {
              "playerName": "Keldon Johnson",
              "status": "out",
              "reason": "Hamstring",
              "usualMinutes": 25.4,
              "reportDate": "2026-12-24"
            }
          ]
        }
      }
    ],
    "predictionBasis": {
      "note": "Estimates from past scores, player stats and the latest loaded injury report, not guarantees. Late lineup changes and rest are not considered.",
      "dataThrough": "2026-12-23",
      "gamesUsed": 7058,
      "trackRecord": [
        {
          "season": {
            "year": 2025,
            "label": "2025-26"
          },
          "gamesTested": 1322,
          "accuracy": 0.6679,
          "baselineAccuracy": 0.5552
        },
        {
          "season": {
            "year": 2026,
            "label": "2026-27"
          },
          "gamesTested": 453,
          "accuracy": 0.6313,
          "baselineAccuracy": 0.5033
        }
      ]
    },
    "standings": [
      {
        "name": "East",
        "teams": [
          {
            "rank": 1,
            "team": {
              "id": 12,
              "name": "Boston Celtics",
              "shortName": "Celtics",
              "abbreviation": "BOS"
            },
            "wins": 22,
            "losses": 8,
            "winRate": 0.7333,
            "gamesBehind": 0.0,
            "lastTen": {
              "wins": 10,
              "losses": 0
            },
            "streak": {
              "result": "win",
              "length": 10
            },
            "averagePointDifference": 9.1
          },
          {
            "rank": 2,
            "team": {
              "id": 28,
              "name": "Miami Heat",
              "shortName": "Heat",
              "abbreviation": "MIA"
            },
            "wins": 20,
            "losses": 10,
            "winRate": 0.6667,
            "gamesBehind": 2.0,
            "lastTen": {
              "wins": 7,
              "losses": 3
            },
            "streak": {
              "result": "loss",
              "length": 1
            },
            "averagePointDifference": 1.7
          }
        ]
      },
      {
        "name": "West",
        "teams": [
          {
            "rank": 1,
            "team": {
              "id": 19,
              "name": "San Antonio Spurs",
              "shortName": "Spurs",
              "abbreviation": "SAS"
            },
            "wins": 26,
            "losses": 6,
            "winRate": 0.8125,
            "gamesBehind": 0.0,
            "lastTen": {
              "wins": 9,
              "losses": 1
            },
            "streak": {
              "result": "win",
              "length": 3
            },
            "averagePointDifference": 9.9
          },
          {
            "rank": 2,
            "team": {
              "id": 1,
              "name": "Los Angeles Lakers",
              "shortName": "Lakers",
              "abbreviation": "LAL"
            },
            "wins": 23,
            "losses": 7,
            "winRate": 0.7667,
            "gamesBehind": 2.0,
            "lastTen": {
              "wins": 7,
              "losses": 3
            },
            "streak": {
              "result": "loss",
              "length": 1
            },
            "averagePointDifference": 4.7
          }
        ]
      }
    ]
  }
}
```

</details>

### List matches

`GET /v2/matches`

Compact matches for schedules and result lists, oldest first unless sorted.

For the latest results, use `status=finished&sort=-startsAt`.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `page` | whole number | `1` | (min 1, max 100000) |
| `pageSize` | whole number | `20` | (min 1, max 100) |
| `season` | whole number |  | Year the season started: 2024 means 2024-25. (min 1946, max 2100) |
| `stage` | `regular_season`, `cup`, `play_in`, `playoffs` |  |  |
| `status` | `scheduled`, `live`, `finished`, `postponed`, `canceled`, `unknown` |  |  |
| `teamId` | whole number |  | (min 1, max 2147483647) |
| `dateFrom` | date |  | First gameDate to include. |
| `dateTo` | date |  | Last gameDate to include. |
| `sort` | `startsAt`, `-startsAt` | `startsAt` | "-startsAt" puts the newest first. |

**`data`:** list of [MatchSummary](#matchsummary)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": [
    {
      "id": 7057,
      "sport": "basketball",
      "competition": {
        "id": "nba",
        "name": "NBA"
      },
      "season": {
        "year": 2026,
        "label": "2026-27"
      },
      "stage": "regular_season",
      "status": "finished",
      "gameDate": "2026-12-23",
      "startsAt": "2026-12-24T03:30:00Z",
      "home": {
        "id": 27,
        "name": "LA Clippers",
        "shortName": "Clippers",
        "abbreviation": "LAC",
        "score": 114
      },
      "away": {
        "id": 2,
        "name": "Golden State Warriors",
        "shortName": "Warriors",
        "abbreviation": "GSW",
        "score": 109
      },
      "winner": "home"
    }
  ],
  "meta": {
    "page": 1,
    "pageSize": 1,
    "totalItems": 7058,
    "totalPages": 7058
  }
}
```

</details>

### Get one match

`GET /v2/matches/{matchId}`

Everything for a match page: the match, recent form, earlier meetings and, if it
hasn't been played, a prediction.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `matchId` | whole number | required |  |

**`data`:** [MatchDetail](#matchdetail)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "id": 7058,
    "sport": "basketball",
    "competition": {
      "id": "nba",
      "name": "NBA"
    },
    "season": {
      "year": 2026,
      "label": "2026-27"
    },
    "stage": "regular_season",
    "status": "scheduled",
    "gameDate": "2026-12-25",
    "startsAt": "2026-12-25T17:00:00Z",
    "home": {
      "id": 11,
      "name": "New York Knicks",
      "shortName": "Knicks",
      "abbreviation": "NYK",
      "score": null
    },
    "away": {
      "id": 19,
      "name": "San Antonio Spurs",
      "shortName": "Spurs",
      "abbreviation": "SAS",
      "score": null
    },
    "winner": null,
    "form": {
      "home": [
        {
          "matchId": 7049,
          "gameDate": "2026-12-23",
          "opponent": {
            "id": 21,
            "name": "Utah Jazz",
            "shortName": "Jazz",
            "abbreviation": "UTA"
          },
          "isHome": true,
          "teamScore": 114,
          "opponentScore": 127,
          "result": "loss"
        },
        {
          "matchId": 7031,
          "gameDate": "2026-12-21",
          "opponent": {
            "id": 14,
            "name": "Cleveland Cavaliers",
            "shortName": "Cavaliers",
            "abbreviation": "CLE"
          },
          "isHome": false,
          "teamScore": 100,
          "opponentScore": 107,
          "result": "loss"
        }
      ],
      "away": [
        {
          "matchId": 7047,
          "gameDate": "2026-12-23",
          "opponent": {
            "id": 4,
            "name": "Brooklyn Nets",
            "shortName": "Nets",
            "abbreviation": "BKN"
          },
          "isHome": false,
          "teamScore": 94,
          "opponentScore": 90,
          "result": "win"
        },
        {
          "matchId": 7037,
          "gameDate": "2026-12-21",
          "opponent": {
            "id": 3,
            "name": "Milwaukee Bucks",
            "shortName": "Bucks",
            "abbreviation": "MIL"
          },
          "isHome": true,
          "teamScore": 118,
          "opponentScore": 103,
          "result": "win"
        }
      ]
    },
    "headToHead": {
      "gamesPlayed": 16,
      "homeWins": 11,
      "awayWins": 5,
      "recentMatches": [
        {
          "id": 6605,
          "sport": "basketball",
          "competition": {
            "id": "nba",
            "name": "NBA"
          },
          "season": {
            "year": 2025,
            "label": "2025-26"
          },
          "stage": "playoffs",
          "status": "finished",
          "gameDate": "2026-06-13",
          "startsAt": "2026-06-14T00:30:00Z",
          "home": {
            "id": 19,
            "name": "San Antonio Spurs",
            "shortName": "Spurs",
            "abbreviation": "SAS",
            "score": 90
          },
          "away": {
            "id": 11,
            "name": "New York Knicks",
            "shortName": "Knicks",
            "abbreviation": "NYK",
            "score": 94
          },
          "winner": "away"
        },
        {
          "id": 6604,
          "sport": "basketball",
          "competition": {
            "id": "nba",
            "name": "NBA"
          },
          "season": {
            "year": 2025,
            "label": "2025-26"
          },
          "stage": "playoffs",
          "status": "finished",
          "gameDate": "2026-06-10",
          "startsAt": "2026-06-11T00:30:00Z",
          "home": {
            "id": 11,
            "name": "New York Knicks",
            "shortName": "Knicks",
            "abbreviation": "NYK",
            "score": 107
          },
          "away": {
            "id": 19,
            "name": "San Antonio Spurs",
            "shortName": "Spurs",
            "abbreviation": "SAS",
            "score": 106
          },
          "winner": "home"
        }
      ]
    },
    "prediction": {
      "pick": "away",
      "confidence": 0.573,
      "homeWinProbability": 0.427,
      "awayWinProbability": 0.573,
      "homeFairDecimalOdds": 2.342,
      "awayFairDecimalOdds": 1.745,
      "homeFairAmericanOdds": 134,
      "awayFairAmericanOdds": -134,
      "homeRating": 1570.8,
      "awayRating": 1637.5,
      "homeGamesUsed": 502,
      "awayGamesUsed": 468
    },
    "predictionBasis": {
      "note": "Estimates from past scores, player stats and the latest loaded injury report, not guarantees. Late lineup changes and rest are not considered.",
      "dataThrough": "2026-12-23",
      "gamesUsed": 7058,
      "trackRecord": [
        {
          "season": {
            "year": 2025,
            "label": "2025-26"
          },
          "gamesTested": 1322,
          "accuracy": 0.6679,
          "baselineAccuracy": 0.5552
        },
        {
          "season": {
            "year": 2026,
            "label": "2026-27"
          },
          "gamesTested": 453,
          "accuracy": 0.6313,
          "baselineAccuracy": 0.5033
        }
      ]
    },
    "absences": {
      "home": [
        {
          "playerName": "Mohamed Diawara",
          "status": "out",
          "reason": "Calf",
          "usualMinutes": 9.7,
          "reportDate": "2026-12-24"
        }
      ],
      "away": [
        {
          "playerName": "De'Aaron Fox",
          "status": "out",
          "reason": "Hamstring",
          "usualMinutes": 33.5,
          "reportDate": "2026-12-24"
        },
        {
          "playerName": "Keldon Johnson",
          "status": "out",
          "reason": "Hamstring",
          "usualMinutes": 25.4,
          "reportDate": "2026-12-24"
        }
      ]
    }
  }
}
```

</details>

### List teams

`GET /v2/teams`

Compact teams in alphabetical order, for menus and team pickers.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `page` | whole number | `1` | (min 1, max 100000) |
| `pageSize` | whole number | `100` | (min 1, max 100) |
| `conference` | text |  | For the NBA, "East" or "West". |

**`data`:** list of [TeamOverview](#teamoverview)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": [
    {
      "id": 29,
      "name": "Atlanta Hawks",
      "shortName": "Hawks",
      "abbreviation": "ATL",
      "city": "Atlanta",
      "conference": "East",
      "division": "Southeast"
    },
    {
      "id": 12,
      "name": "Boston Celtics",
      "shortName": "Celtics",
      "abbreviation": "BOS",
      "city": "Boston",
      "conference": "East",
      "division": "Atlantic"
    }
  ],
  "meta": {
    "page": 1,
    "pageSize": 2,
    "totalItems": 30,
    "totalPages": 15
  }
}
```

</details>

### Get one team

`GET /v2/teams/{teamId}`

Everything for a team page: record, home and away split, scoring, recent form,
current rating and next match.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `teamId` | whole number | required |  |
| `season` | whole number |  | Defaults to the latest season. (min 1946, max 2100) |

**`data`:** [TeamProfile](#teamprofile)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "id": 12,
    "name": "Boston Celtics",
    "shortName": "Celtics",
    "abbreviation": "BOS",
    "city": "Boston",
    "conference": "East",
    "division": "Atlantic",
    "sport": "basketball",
    "competition": {
      "id": "nba",
      "name": "NBA"
    },
    "season": {
      "year": 2026,
      "label": "2026-27"
    },
    "record": {
      "wins": 22,
      "losses": 8,
      "gamesPlayed": 30,
      "winRate": 0.7333
    },
    "homeRecord": {
      "wins": 12,
      "losses": 2,
      "gamesPlayed": 14,
      "winRate": 0.8571
    },
    "awayRecord": {
      "wins": 10,
      "losses": 6,
      "gamesPlayed": 16,
      "winRate": 0.625
    },
    "scoring": {
      "pointsPerGame": 113.6,
      "pointsAllowedPerGame": 104.5,
      "averagePointDifference": 9.1
    },
    "streak": {
      "result": "win",
      "length": 10
    },
    "currentRating": 1660.9,
    "recentForm": [
      {
        "matchId": 7046,
        "gameDate": "2026-12-23",
        "opponent": {
          "id": 23,
          "name": "Portland Trail Blazers",
          "shortName": "Trail Blazers",
          "abbreviation": "POR"
        },
        "isHome": true,
        "teamScore": 107,
        "opponentScore": 104,
        "result": "win"
      },
      {
        "matchId": 7027,
        "gameDate": "2026-12-20",
        "opponent": {
          "id": 7,
          "name": "Detroit Pistons",
          "shortName": "Pistons",
          "abbreviation": "DET"
        },
        "isHome": true,
        "teamScore": 118,
        "opponentScore": 115,
        "result": "win"
      }
    ],
    "nextMatch": {
      "id": 7059,
      "sport": "basketball",
      "competition": {
        "id": "nba",
        "name": "NBA"
      },
      "season": {
        "year": 2026,
        "label": "2026-27"
      },
      "stage": "regular_season",
      "status": "scheduled",
      "gameDate": "2026-12-25",
      "startsAt": "2026-12-25T19:30:00Z",
      "home": {
        "id": 12,
        "name": "Boston Celtics",
        "shortName": "Celtics",
        "abbreviation": "BOS",
        "score": null
      },
      "away": {
        "id": 28,
        "name": "Miami Heat",
        "shortName": "Heat",
        "abbreviation": "MIA",
        "score": null
      },
      "winner": null
    }
  }
}
```

</details>

### Get the standings

`GET /v2/standings`

Regular-season tables for each conference.

Teams with equal records are sorted by point difference. The NBA uses other
tiebreakers, so those teams can be in a different order from the official table.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `season` | whole number |  | Defaults to the latest season. (min 1946, max 2100) |

**`data`:** [Standings](#standings)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "season": {
      "year": 2026,
      "label": "2026-27"
    },
    "conferences": [
      {
        "name": "East",
        "teams": [
          {
            "rank": 1,
            "team": {
              "id": 12,
              "name": "Boston Celtics",
              "shortName": "Celtics",
              "abbreviation": "BOS"
            },
            "wins": 22,
            "losses": 8,
            "winRate": 0.7333,
            "gamesBehind": 0.0,
            "lastTen": {
              "wins": 10,
              "losses": 0
            },
            "streak": {
              "result": "win",
              "length": 10
            },
            "averagePointDifference": 9.1
          },
          {
            "rank": 2,
            "team": {
              "id": 28,
              "name": "Miami Heat",
              "shortName": "Heat",
              "abbreviation": "MIA"
            },
            "wins": 20,
            "losses": 10,
            "winRate": 0.6667,
            "gamesBehind": 2.0,
            "lastTen": {
              "wins": 7,
              "losses": 3
            },
            "streak": {
              "result": "loss",
              "length": 1
            },
            "averagePointDifference": 1.7
          }
        ]
      },
      {
        "name": "West",
        "teams": [
          {
            "rank": 1,
            "team": {
              "id": 19,
              "name": "San Antonio Spurs",
              "shortName": "Spurs",
              "abbreviation": "SAS"
            },
            "wins": 26,
            "losses": 6,
            "winRate": 0.8125,
            "gamesBehind": 0.0,
            "lastTen": {
              "wins": 9,
              "losses": 1
            },
            "streak": {
              "result": "win",
              "length": 3
            },
            "averagePointDifference": 9.9
          },
          {
            "rank": 2,
            "team": {
              "id": 1,
              "name": "Los Angeles Lakers",
              "shortName": "Lakers",
              "abbreviation": "LAL"
            },
            "wins": 23,
            "losses": 7,
            "winRate": 0.7667,
            "gamesBehind": 2.0,
            "lastTen": {
              "wins": 7,
              "losses": 3
            },
            "streak": {
              "result": "loss",
              "length": 1
            },
            "averagePointDifference": 4.7
          }
        ]
      }
    ]
  }
}
```

</details>

### Compare teams

`GET /v2/analytics/teams`

League averages and one row of statistics per team, for dashboards and charts.

Only teams that played in the chosen season and stage are included.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `season` | whole number |  | Defaults to the latest season. (min 1946, max 2100) |
| `stage` | `regular_season`, `cup`, `play_in`, `playoffs` | `regular_season` |  |
| `sort` | `winRate`, `-winRate`, `pointsPerGame`, `-pointsPerGame`, `pointsAllowedPerGame`, `-pointsAllowedPerGame`, `averagePointDifference`, `-averagePointDifference`, `currentRating`, `-currentRating` | `-winRate` | "-" in front means highest first. |

**`data`:** [AnalyticsReport](#analyticsreport)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "season": {
      "year": 2026,
      "label": "2026-27"
    },
    "stage": "regular_season",
    "league": {
      "gamesPlayed": 452,
      "pointsPerTeamPerGame": 112.6,
      "homeWinRate": 0.5022
    },
    "teams": [
      {
        "team": {
          "id": 19,
          "name": "San Antonio Spurs",
          "shortName": "Spurs",
          "abbreviation": "SAS"
        },
        "conference": "West",
        "record": {
          "wins": 26,
          "losses": 6,
          "gamesPlayed": 32,
          "winRate": 0.8125
        },
        "pointsPerGame": 115.6,
        "pointsAllowedPerGame": 105.7,
        "averagePointDifference": 9.9,
        "homeWinRate": 0.75,
        "awayWinRate": 0.875,
        "lastTen": {
          "wins": 9,
          "losses": 1
        },
        "streak": {
          "result": "win",
          "length": 3
        },
        "currentRating": 1637.5
      },
      {
        "team": {
          "id": 1,
          "name": "Los Angeles Lakers",
          "shortName": "Lakers",
          "abbreviation": "LAL"
        },
        "conference": "West",
        "record": {
          "wins": 23,
          "losses": 7,
          "gamesPlayed": 30,
          "winRate": 0.7667
        },
        "pointsPerGame": 117.1,
        "pointsAllowedPerGame": 112.4,
        "averagePointDifference": 4.7,
        "homeWinRate": 0.7143,
        "awayWinRate": 0.8125,
        "lastTen": {
          "wins": 7,
          "losses": 3
        },
        "streak": {
          "result": "loss",
          "length": 1
        },
        "currentRating": 1609.2
      }
    ]
  }
}
```

</details>

### Predict any matchup

`GET /v2/predictions/matchup`

Estimate who would win if two teams played now, even if no match is scheduled.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `homeTeamId` | whole number | required | (min 1, max 2147483647) |
| `awayTeamId` | whole number | required | (min 1, max 2147483647) |
| `neutralVenue` | true/false | `False` | True if neither team is at home. |

**`data`:** [Matchup](#matchup)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "home": {
      "id": 12,
      "name": "Boston Celtics",
      "shortName": "Celtics",
      "abbreviation": "BOS"
    },
    "away": {
      "id": 1,
      "name": "Los Angeles Lakers",
      "shortName": "Lakers",
      "abbreviation": "LAL"
    },
    "isNeutralVenue": false,
    "prediction": {
      "pick": "home",
      "confidence": 0.6248,
      "homeWinProbability": 0.6248,
      "awayWinProbability": 0.3752,
      "homeFairDecimalOdds": 1.601,
      "awayFairDecimalOdds": 2.665,
      "homeFairAmericanOdds": -167,
      "awayFairAmericanOdds": 167,
      "homeRating": 1660.9,
      "awayRating": 1609.2,
      "homeGamesUsed": 522,
      "awayGamesUsed": 479
    },
    "predictionBasis": {
      "note": "Estimates from past scores, player stats and the latest loaded injury report, not guarantees. Late lineup changes and rest are not considered.",
      "dataThrough": "2026-12-23",
      "gamesUsed": 7058,
      "trackRecord": [
        {
          "season": {
            "year": 2025,
            "label": "2025-26"
          },
          "gamesTested": 1322,
          "accuracy": 0.6679,
          "baselineAccuracy": 0.5552
        },
        {
          "season": {
            "year": 2026,
            "label": "2026-27"
          },
          "gamesTested": 453,
          "accuracy": 0.6313,
          "baselineAccuracy": 0.5033
        }
      ]
    }
  }
}
```

</details>

### Get the model's test results

`GET /v2/predictions/model`

How the prediction model works and how well it did on seasons it hadn't seen.

**`data`:** [ModelInfo](#modelinfo)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "method": "Elo ratings adjusted for available players",
    "settings": {
      "kFactor": 6.0,
      "homeAdvantage": 50.0,
      "seasonCarryover": 0.7,
      "usesMarginOfVictory": true,
      "lineupWeight": 300.0,
      "lineupLearningWeight": 200.0
    },
    "warmUpSeason": {
      "year": 2021,
      "label": "2021-22"
    },
    "tuningSeasons": [
      {
        "year": 2022,
        "label": "2022-23"
      },
      {
        "year": 2023,
        "label": "2023-24"
      }
    ],
    "evaluations": [
      {
        "season": {
          "year": 2025,
          "label": "2025-26"
        },
        "gamesTested": 1322,
        "model": {
          "accuracy": 0.6679,
          "logLoss": 0.6019,
          "brierScore": 0.2074
        },
        "baseline": {
          "accuracy": 0.5552,
          "logLoss": 0.6871,
          "brierScore": 0.247
        },
        "calibration": [
          {
            "probabilityFrom": 0.0,
            "probabilityTo": 0.1,
            "games": 2,
            "averagePredicted": 0.0805,
            "actualWinRate": 0.0
          },
          {
            "probabilityFrom": 0.1,
            "probabilityTo": 0.2,
            "games": 38,
            "averagePredicted": 0.1586,
            "actualWinRate": 0.0789
          }
        ]
      },
      {
        "season": {
          "year": 2026,
          "label": "2026-27"
        },
        "gamesTested": 453,
        "model": {
          "accuracy": 0.6313,
          "logLoss": 0.6319,
          "brierScore": 0.2213
        },
        "baseline": {
          "accuracy": 0.5033,
          "logLoss": 0.6991,
          "brierScore": 0.253
        },
        "calibration": [
          {
            "probabilityFrom": 0.1,
            "probabilityTo": 0.2,
            "games": 5,
            "averagePredicted": 0.1597,
            "actualWinRate": 0.2
          },
          {
            "probabilityFrom": 0.2,
            "probabilityTo": 0.3,
            "games": 41,
            "averagePredicted": 0.2616,
            "actualWinRate": 0.2195
          }
        ]
      }
    ]
  }
}
```

</details>

### Predict scheduled matches

`GET /v2/predictions/upcoming`

Scheduled matches with predictions, soonest first or strongest picks first. Marking
players changes every match they're in, so also choose a day.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `out` | text | `` | Player IDs you know are out, such as 12,57. |
| `playing` | text | `` | Player IDs you know are playing. out wins if a player is in both. |
| `page` | whole number | `1` | (min 1, max 100000) |
| `pageSize` | whole number | `20` | (min 1, max 100) |
| `teamId` | whole number |  | (min 1, max 2147483647) |
| `dateFrom` | date |  | Defaults to today in New York. |
| `dateTo` | date |  | Last gameDate to include. |
| `sort` | `startsAt`, `-confidence` | `startsAt` | "-confidence" puts the strongest picks first. |

**`data`:** list of [PredictedMatch](#predictedmatch)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": [
    {
      "id": 7787,
      "sport": "basketball",
      "competition": {
        "id": "nba",
        "name": "NBA"
      },
      "season": {
        "year": 2026,
        "label": "2026-27"
      },
      "stage": "regular_season",
      "status": "scheduled",
      "gameDate": "2027-04-06",
      "startsAt": "2027-04-07T00:00:00Z",
      "home": {
        "id": 19,
        "name": "San Antonio Spurs",
        "shortName": "Spurs",
        "abbreviation": "SAS",
        "score": null
      },
      "away": {
        "id": 24,
        "name": "Sacramento Kings",
        "shortName": "Kings",
        "abbreviation": "SAC",
        "score": null
      },
      "winner": null,
      "prediction": {
        "pick": "home",
        "confidence": 0.9179,
        "homeWinProbability": 0.9179,
        "awayWinProbability": 0.0821,
        "homeFairDecimalOdds": 1.089,
        "awayFairDecimalOdds": 12.175,
        "homeFairAmericanOdds": -1117,
        "awayFairAmericanOdds": 1117,
        "homeRating": 1637.5,
        "awayRating": 1348.1,
        "homeGamesUsed": 468,
        "awayGamesUsed": 449
      },
      "absences": {
        "home": [],
        "away": []
      }
    }
  ],
  "meta": {
    "page": 1,
    "pageSize": 1,
    "totalItems": 778,
    "totalPages": 778
  }
}
```

</details>

### Check past predictions

`GET /v2/predictions/history`

Finished matches with the prediction made before each one, and whether it was right.

Each prediction uses only games on earlier dates. Seasons used to choose the model's
settings are left out, because their results would look better than they should.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `season` | whole number |  | Defaults to every season not used for tuning. (min 1946, max 2100) |
| `teamId` | whole number |  | (min 1, max 2147483647) |
| `page` | whole number | `1` | (min 1, max 100000) |
| `pageSize` | whole number | `20` | (min 1, max 100) |
| `result` | `correct`, `wrong` |  |  |
| `minConfidence` | number | `0.5` | (min 0.5, max 1) |
| `sort` | `startsAt`, `-startsAt`, `confidence`, `-confidence` | `-startsAt` |  |

**`data`:** list of [CheckedMatch](#checkedmatch)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": [
    {
      "id": 7057,
      "sport": "basketball",
      "competition": {
        "id": "nba",
        "name": "NBA"
      },
      "season": {
        "year": 2026,
        "label": "2026-27"
      },
      "stage": "regular_season",
      "status": "finished",
      "gameDate": "2026-12-23",
      "startsAt": "2026-12-24T03:30:00Z",
      "home": {
        "id": 27,
        "name": "LA Clippers",
        "shortName": "Clippers",
        "abbreviation": "LAC",
        "score": 114
      },
      "away": {
        "id": 2,
        "name": "Golden State Warriors",
        "shortName": "Warriors",
        "abbreviation": "GSW",
        "score": 109
      },
      "winner": "home",
      "prediction": {
        "pick": "home",
        "confidence": 0.5539,
        "homeWinProbability": 0.5539,
        "awayWinProbability": 0.4461,
        "wasCorrect": true
      }
    }
  ],
  "meta": {
    "page": 1,
    "pageSize": 1,
    "totalItems": 1775,
    "totalPages": 1775
  }
}
```

</details>

### Summarize past predictions

`GET /v2/predictions/performance`

How often predictions were right, overall and by confidence.

Covers the same matches as the history endpoint.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `season` | whole number |  | Defaults to every season not used for tuning. (min 1946, max 2100) |
| `teamId` | whole number |  | (min 1, max 2147483647) |

**`data`:** [Performance](#performance)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "availableSeasons": [
      {
        "year": 2025,
        "label": "2025-26"
      },
      {
        "year": 2026,
        "label": "2026-27"
      }
    ],
    "gamesTested": 1775,
    "correct": 1169,
    "accuracy": 0.6586,
    "homeTeamAccuracy": 0.542,
    "byConfidence": [
      {
        "confidenceFrom": 0.5,
        "confidenceTo": 0.6,
        "games": 624,
        "correct": 324,
        "accuracy": 0.5192,
        "averageConfidence": 0.5488
      },
      {
        "confidenceFrom": 0.6,
        "confidenceTo": 0.7,
        "games": 501,
        "correct": 343,
        "accuracy": 0.6846,
        "averageConfidence": 0.6502
      }
    ]
  }
}
```

</details>

### Predict player stats

`GET /v2/predictions/player-stats`

Projections for the next 14 days, with the chance of going over or under the
player's own average. Chances assume the player plays.

Players who are out, or have played too little this season, aren't listed. Use the line
endpoint for a line from a sportsbook.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `page` | whole number | `1` | (min 1, max 100000) |
| `pageSize` | whole number | `20` | (min 1, max 100) |
| `stat` | `points`, `rebounds`, `assists`, `threes`, `steals`, `blocks`, `turnovers`, `fieldGoals`, `freeThrows`, `pointsReboundsAssists`, `pointsRebounds`, `pointsAssists`, `reboundsAssists`, `stealsBlocks` |  | Defaults to every stat. |
| `dateFrom` | date |  | Defaults to today in New York. |
| `dateTo` | date |  | Last gameDate to include. |
| `teamId` | whole number |  | (min 1, max 2147483647) |
| `matchId` | whole number |  | (min 1, max 2147483647) |
| `player` | text |  | Part of a player's name. |
| `sort` | `startsAt`, `-confidence`, `-projection` | `-confidence` | "-confidence" puts the strongest picks first. |

**`data`:** list of [UpcomingPlayerStat](#upcomingplayerstat)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": [
    {
      "stat": "points",
      "player": {
        "id": 457,
        "name": "Shai Gilgeous-Alexander"
      },
      "match": {
        "id": 7123,
        "gameDate": "2027-01-02",
        "startsAt": "2027-01-03T01:00:00Z"
      },
      "team": {
        "id": 22,
        "name": "Oklahoma City Thunder",
        "shortName": "Thunder",
        "abbreviation": "OKC"
      },
      "opponent": {
        "id": 21,
        "name": "Utah Jazz",
        "shortName": "Jazz",
        "abbreviation": "UTA"
      },
      "isHome": true,
      "projection": 35.1,
      "seasonAverage": 30.5,
      "seasonGames": 29,
      "line": 30.5,
      "pick": "over",
      "confidence": 0.6383,
      "overProbability": 0.6383,
      "underProbability": 0.3617,
      "reasons": [
        {
          "factor": "form",
          "effect": 0.054
        },
        {
          "factor": "opponent",
          "effect": 0.047
        }
      ],
      "recentMinutes": 35.2,
      "seasonMinutes": 34.4,
      "isQuestionable": false,
      "likelyRange": {
        "low": 23,
        "high": 48
      },
      "recentGames": [
        20,
        31
      ]
    }
  ],
  "meta": {
    "page": 1,
    "pageSize": 1,
    "totalItems": 2681,
    "totalPages": 2681
  }
}
```

</details>

### Check any line

`GET /v2/predictions/player-stats/line`

The chance of a player going over, under or exactly a line you choose. Say who is
out or playing if you know more than the injury report.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `out` | text | `` | Player IDs you know are out, such as 12,57. |
| `playing` | text | `` | Player IDs you know are playing. out wins if a player is in both. |
| `matchId` | whole number | required | (min 1, max 2147483647) |
| `stat` | `points`, `rebounds`, `assists`, `threes`, `steals`, `blocks`, `turnovers`, `fieldGoals`, `freeThrows`, `pointsReboundsAssists`, `pointsRebounds`, `pointsAssists`, `reboundsAssists`, `stealsBlocks` | required |  |
| `playerId` | whole number | required | (min 1, max 2147483647) |
| `line` | number | required | Such as 24.5. Whole numbers can tie. (min 0.5, max 100) |

**`data`:** [StatLine](#statline)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "stat": "points",
    "line": 25.0,
    "pick": "over",
    "overProbability": 0.8048,
    "underProbability": 0.1665,
    "tieProbability": 0.0287,
    "projection": 35.1
  }
}
```

</details>

### List who may play on a day

`GET /v2/predictions/player-stats/roster`

Every team's regulars for a day, with their status on the injury report. Use the IDs
in `out` and `playing` on other endpoints when you know something newer.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `date` | date | required | A gameDate. |

**`data`:** [DayRoster](#dayroster)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "gameDate": "2026-12-26",
    "players": [
      {
        "player": {
          "id": 74,
          "name": "Devin Booker"
        },
        "team": {
          "id": 25,
          "name": "Phoenix Suns",
          "shortName": "Suns",
          "abbreviation": "PHX"
        },
        "usualMinutes": 35.1,
        "status": "playing",
        "missProbability": 0.0,
        "matchId": 7069
      },
      {
        "player": {
          "id": 974,
          "name": "Cooper Flagg"
        },
        "team": {
          "id": 30,
          "name": "Dallas Mavericks",
          "shortName": "Mavericks",
          "abbreviation": "DAL"
        },
        "usualMinutes": 34.9,
        "status": "playing",
        "missProbability": 0.0,
        "matchId": 7069
      }
    ]
  }
}
```

</details>

### Say who is out

`GET /v2/predictions/player-stats/lineup`

One upcoming game's players and picks. Mark players as out or playing to redo the win
chance and every projection, because knowing who is missing helps more than anything else.

Players who are out on the injury report have no projections, even if you say they're
playing. Marking them still changes their teammates' projections.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `out` | text | `` | Player IDs you know are out, such as 12,57. |
| `playing` | text | `` | Player IDs you know are playing. out wins if a player is in both. |
| `matchId` | whole number | required | (min 1, max 2147483647) |

**`data`:** [GameLineup](#gamelineup)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "match": {
      "id": 7058,
      "sport": "basketball",
      "competition": {
        "id": "nba",
        "name": "NBA"
      },
      "season": {
        "year": 2026,
        "label": "2026-27"
      },
      "stage": "regular_season",
      "status": "scheduled",
      "gameDate": "2026-12-25",
      "startsAt": "2026-12-25T17:00:00Z",
      "home": {
        "id": 11,
        "name": "New York Knicks",
        "shortName": "Knicks",
        "abbreviation": "NYK",
        "score": null
      },
      "away": {
        "id": 19,
        "name": "San Antonio Spurs",
        "shortName": "Spurs",
        "abbreviation": "SAS",
        "score": null
      },
      "winner": null,
      "prediction": {
        "pick": "away",
        "confidence": 0.573,
        "homeWinProbability": 0.427,
        "awayWinProbability": 0.573,
        "homeFairDecimalOdds": 2.342,
        "awayFairDecimalOdds": 1.745,
        "homeFairAmericanOdds": 134,
        "awayFairAmericanOdds": -134,
        "homeRating": 1570.8,
        "awayRating": 1637.5,
        "homeGamesUsed": 502,
        "awayGamesUsed": 468
      },
      "absences": {
        "home": [
          {
            "playerName": "Mohamed Diawara",
            "status": "out",
            "reason": "Calf",
            "usualMinutes": 9.7,
            "reportDate": "2026-12-24"
          }
        ],
        "away": [
          {
            "playerName": "De'Aaron Fox",
            "status": "out",
            "reason": "Hamstring",
            "usualMinutes": 33.5,
            "reportDate": "2026-12-24"
          },
          {
            "playerName": "Keldon Johnson",
            "status": "out",
            "reason": "Hamstring",
            "usualMinutes": 25.4,
            "reportDate": "2026-12-24"
          }
        ]
      }
    },
    "homeWinProbabilityBefore": 0.427,
    "roster": [
      {
        "player": {
          "id": 43,
          "name": "Jalen Brunson"
        },
        "team": {
          "id": 11,
          "name": "New York Knicks",
          "shortName": "Knicks",
          "abbreviation": "NYK"
        },
        "usualMinutes": 36.0,
        "status": "playing",
        "missProbability": 0.0
      },
      {
        "player": {
          "id": 124,
          "name": "OG Anunoby"
        },
        "team": {
          "id": 11,
          "name": "New York Knicks",
          "shortName": "Knicks",
          "abbreviation": "NYK"
        },
        "usualMinutes": 33.6,
        "status": "playing",
        "missProbability": 0.0
      }
    ],
    "picks": [
      {
        "stat": "freeThrows",
        "player": {
          "id": 124,
          "name": "OG Anunoby"
        },
        "match": {
          "id": 7058,
          "gameDate": "2026-12-25",
          "startsAt": "2026-12-25T17:00:00Z"
        },
        "team": {
          "id": 11,
          "name": "New York Knicks",
          "shortName": "Knicks",
          "abbreviation": "NYK"
        },
        "opponent": {
          "id": 19,
          "name": "San Antonio Spurs",
          "shortName": "Spurs",
          "abbreviation": "SAS"
        },
        "isHome": true,
        "projection": 2.5,
        "seasonAverage": 4.0,
        "seasonGames": 24,
        "line": 4.5,
        "pick": "under",
        "confidence": 0.8103,
        "overProbability": 0.1897,
        "underProbability": 0.8103,
        "reasons": [
          {
            "factor": "form",
            "effect": -0.305
          },
          {
            "factor": "opponent",
            "effect": -0.103
          }
        ],
        "recentMinutes": 33.1,
        "seasonMinutes": 33.5,
        "isQuestionable": false,
        "likelyRange": {
          "low": 0,
          "high": 6
        },
        "recentGames": [
          2,
          0
        ],
        "averageAloneProbability": 0.6188,
        "projectionBefore": 2.5,
        "isStrong": true
      },
      {
        "stat": "steals",
        "player": {
          "id": 247,
          "name": "Devin Vassell"
        },
        "match": {
          "id": 7058,
          "gameDate": "2026-12-25",
          "startsAt": "2026-12-25T17:00:00Z"
        },
        "team": {
          "id": 19,
          "name": "San Antonio Spurs",
          "shortName": "Spurs",
          "abbreviation": "SAS"
        },
        "opponent": {
          "id": 11,
          "name": "New York Knicks",
          "shortName": "Knicks",
          "abbreviation": "NYK"
        },
        "isHome": false,
        "projection": 1.0,
        "seasonAverage": 1.6,
        "seasonGames": 30,
        "line": 1.5,
        "pick": "under",
        "confidence": 0.7047,
        "overProbability": 0.2953,
        "underProbability": 0.7047,
        "reasons": [
          {
            "factor": "form",
            "effect": -0.282
          },
          {
            "factor": "opponent",
            "effect": -0.096
          }
        ],
        "recentMinutes": 32.5,
        "seasonMinutes": 31.6,
        "isQuestionable": false,
        "likelyRange": {
          "low": 0,
          "high": 2
        },
        "recentGames": [
          0,
          2
        ],
        "averageAloneProbability": 0.5272,
        "projectionBefore": 1.0,
        "isStrong": true
      }
    ]
  }
}
```

</details>

### Check past player stats

`GET /v2/predictions/player-stats/history`

Past projections next to what really happened.

Each used only earlier games. Seasons used to choose the settings are left out.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `season` | whole number |  | Defaults to every season not used for tuning. (min 1946, max 2100) |
| `page` | whole number | `1` | (min 1, max 100000) |
| `pageSize` | whole number | `20` | (min 1, max 100) |
| `stat` | `points`, `rebounds`, `assists`, `threes`, `steals`, `blocks`, `turnovers`, `fieldGoals`, `freeThrows`, `pointsReboundsAssists`, `pointsRebounds`, `pointsAssists`, `reboundsAssists`, `stealsBlocks` |  | Defaults to every stat. |
| `teamId` | whole number |  | (min 1, max 2147483647) |
| `player` | text |  | Part of a player's name. |
| `result` | `correct`, `wrong` |  |  |
| `minConfidence` | number | `0.5` | (min 0.5, max 1) |
| `sort` | `startsAt`, `-startsAt`, `-confidence` | `-startsAt` |  |

**`data`:** list of [CheckedPlayerStat](#checkedplayerstat)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": [
    {
      "stat": "rebounds",
      "player": {
        "id": 108,
        "name": "Charles Bassey"
      },
      "match": {
        "id": 7057,
        "gameDate": "2026-12-23",
        "startsAt": "2026-12-24T03:30:00Z"
      },
      "team": {
        "id": 2,
        "name": "Golden State Warriors",
        "shortName": "Warriors",
        "abbreviation": "GSW"
      },
      "opponent": {
        "id": 27,
        "name": "LA Clippers",
        "shortName": "Clippers",
        "abbreviation": "LAC"
      },
      "isHome": false,
      "projection": 9.9,
      "seasonAverage": 7.0,
      "seasonGames": 27,
      "line": 6.5,
      "pick": "over",
      "confidence": 0.8083,
      "overProbability": 0.8083,
      "underProbability": 0.1917,
      "actual": 5,
      "wasCorrect": false
    }
  ],
  "meta": {
    "page": 1,
    "pageSize": 1,
    "totalItems": 29118,
    "totalPages": 29118
  }
}
```

</details>

### Summarize past player stats

`GET /v2/predictions/player-stats/performance`

How often picks were right for each stat, overall and by confidence.

The line is each player's season average, because bookmakers' lines aren't available.
Real lines are harder to beat.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `season` | whole number |  | Defaults to every season not used for tuning. (min 1946, max 2100) |

**`data`:** [StatsPerformance](#statsperformance)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "availableSeasons": [
      {
        "year": 2025,
        "label": "2025-26"
      },
      {
        "year": 2026,
        "label": "2026-27"
      }
    ],
    "stats": [
      {
        "stat": "points",
        "predictionsTested": 29118,
        "correct": 17056,
        "accuracy": 0.5858,
        "simpleAccuracy": 0.531,
        "averageMiss": 4.73,
        "seasonAverageMiss": 4.9,
        "byConfidence": [
          {
            "confidenceFrom": 0.5,
            "confidenceTo": 0.6,
            "games": 18195,
            "correct": 9902,
            "accuracy": 0.5442,
            "averageConfidence": 0.5474
          },
          {
            "confidenceFrom": 0.6,
            "confidenceTo": 0.7,
            "games": 8908,
            "correct": 5631,
            "accuracy": 0.6321,
            "averageConfidence": 0.6397
          }
        ]
      },
      {
        "stat": "rebounds",
        "predictionsTested": 29118,
        "correct": 17219,
        "accuracy": 0.5914,
        "simpleAccuracy": 0.5381,
        "averageMiss": 1.92,
        "seasonAverageMiss": 1.97,
        "byConfidence": [
          {
            "confidenceFrom": 0.5,
            "confidenceTo": 0.6,
            "games": 17868,
            "correct": 9774,
            "accuracy": 0.547,
            "averageConfidence": 0.547
          },
          {
            "confidenceFrom": 0.6,
            "confidenceTo": 0.7,
            "games": 8498,
            "correct": 5398,
            "accuracy": 0.6352,
            "averageConfidence": 0.6402
          }
        ]
      }
    ]
  }
}
```

</details>

### Get a day's best picks

`GET /v2/predictions/best-bets`

The most likely winners, and the player picks that say the most beyond a player's
average. Questionable players are left out. Marking players as out or playing redoes
both lists, and hidden bets are replaced by the next best ones.

A likely pick is only a good bet if the odds pay enough. If sportsbook odds are loaded,
`valueBets` compares them with the model. Otherwise, compare each pick with the odds
you're offered.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `out` | text | `` | Player IDs you know are out, such as 12,57. |
| `playing` | text | `` | Player IDs you know are playing. out wins if a player is in both. |
| `date` | date |  | Defaults to the next day with games, from today in New York. |
| `bets` | `all`, `popular` | `all` | "popular" ranks only points, rebounds, assists, threes and their combinations, which most sportsbooks offer. |
| `hide` | text | `` | Player bets your sportsbook doesn't have, such as 12:steals,57:points. The next best ones take their place. |

**`data`:** [BestBets](#bestbets)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "gameDate": "2026-12-25",
    "availableDates": [
      "2026-12-25",
      "2026-12-26"
    ],
    "dataUpdatedAt": "2026-12-25T01:05:40.407012Z",
    "injuryReportDate": "2026-12-24",
    "oddsLoadedAt": null,
    "cushion": 0.05,
    "valueBets": [],
    "winners": [
      {
        "id": 7060,
        "sport": "basketball",
        "competition": {
          "id": "nba",
          "name": "NBA"
        },
        "season": {
          "year": 2026,
          "label": "2026-27"
        },
        "stage": "regular_season",
        "status": "scheduled",
        "gameDate": "2026-12-25",
        "startsAt": "2026-12-25T22:00:00Z",
        "home": {
          "id": 1,
          "name": "Los Angeles Lakers",
          "shortName": "Lakers",
          "abbreviation": "LAL",
          "score": null
        },
        "away": {
          "id": 18,
          "name": "Philadelphia 76ers",
          "shortName": "76ers",
          "abbreviation": "PHI",
          "score": null
        },
        "winner": null,
        "prediction": {
          "pick": "home",
          "confidence": 0.7226,
          "homeWinProbability": 0.7226,
          "awayWinProbability": 0.2774,
          "homeFairDecimalOdds": 1.384,
          "awayFairDecimalOdds": 3.605,
          "homeFairAmericanOdds": -261,
          "awayFairAmericanOdds": 261,
          "homeRating": 1609.2,
          "awayRating": 1502.9,
          "homeGamesUsed": 479,
          "awayGamesUsed": 482
        },
        "absences": {
          "home": [
            {
              "playerName": "Luka Doncic",
              "status": "questionable",
              "reason": "Quadriceps",
              "usualMinutes": 36.5,
              "reportDate": "2026-12-24"
            }
          ],
          "away": [
            {
              "playerName": "Joel Embiid",
              "status": "out",
              "reason": "Ankle",
              "usualMinutes": 33.5,
              "reportDate": "2026-12-24"
            }
          ]
        }
      },
      {
        "id": 7059,
        "sport": "basketball",
        "competition": {
          "id": "nba",
          "name": "NBA"
        },
        "season": {
          "year": 2026,
          "label": "2026-27"
        },
        "stage": "regular_season",
        "status": "scheduled",
        "gameDate": "2026-12-25",
        "startsAt": "2026-12-25T19:30:00Z",
        "home": {
          "id": 12,
          "name": "Boston Celtics",
          "shortName": "Celtics",
          "abbreviation": "BOS",
          "score": null
        },
        "away": {
          "id": 28,
          "name": "Miami Heat",
          "shortName": "Heat",
          "abbreviation": "MIA",
          "score": null
        },
        "winner": null,
        "prediction": {
          "pick": "home",
          "confidence": 0.7012,
          "homeWinProbability": 0.7012,
          "awayWinProbability": 0.2988,
          "homeFairDecimalOdds": 1.426,
          "awayFairDecimalOdds": 3.347,
          "homeFairAmericanOdds": -235,
          "awayFairAmericanOdds": 235,
          "homeRating": 1660.9,
          "awayRating": 1522.6,
          "homeGamesUsed": 522,
          "awayGamesUsed": 497
        },
        "absences": {
          "home": [],
          "away": []
        }
      }
    ],
    "players": [
      {
        "stat": "blocks",
        "player": {
          "id": 5,
          "name": "Klay Thompson"
        },
        "match": {
          "id": 7059,
          "gameDate": "2026-12-25",
          "startsAt": "2026-12-25T19:30:00Z"
        },
        "team": {
          "id": 28,
          "name": "Miami Heat",
          "shortName": "Heat",
          "abbreviation": "MIA"
        },
        "opponent": {
          "id": 12,
          "name": "Boston Celtics",
          "shortName": "Celtics",
          "abbreviation": "BOS"
        },
        "isHome": false,
        "projection": 0.4,
        "seasonAverage": 0.8,
        "seasonGames": 29,
        "line": 0.5,
        "pick": "under",
        "confidence": 0.7013,
        "overProbability": 0.2987,
        "underProbability": 0.7013,
        "reasons": [
          {
            "factor": "form",
            "effect": -0.379
          },
          {
            "factor": "opponent",
            "effect": -0.145
          }
        ],
        "recentMinutes": 25.4,
        "seasonMinutes": 24.8,
        "isQuestionable": false,
        "likelyRange": {
          "low": 0,
          "high": 1
        },
        "recentGames": [
          3,
          1
        ],
        "averageAloneProbability": 0.4716
      },
      {
        "stat": "steals",
        "player": {
          "id": 608,
          "name": "Christian Braun"
        },
        "match": {
          "id": 7062,
          "gameDate": "2026-12-25",
          "startsAt": "2026-12-26T03:30:00Z"
        },
        "team": {
          "id": 26,
          "name": "Denver Nuggets",
          "shortName": "Nuggets",
          "abbreviation": "DEN"
        },
        "opponent": {
          "id": 2,
          "name": "Golden State Warriors",
          "shortName": "Warriors",
          "abbreviation": "GSW"
        },
        "isHome": false,
        "projection": 0.9,
        "seasonAverage": 1.6,
        "seasonGames": 27,
        "line": 1.5,
        "pick": "under",
        "confidence": 0.769,
        "overProbability": 0.231,
        "underProbability": 0.769,
        "reasons": [
          {
            "factor": "form",
            "effect": -0.475
          },
          {
            "factor": "opponent",
            "effect": 0.082
          }
        ],
        "recentMinutes": 28.9,
        "seasonMinutes": 31.9,
        "isQuestionable": false,
        "likelyRange": {
          "low": 0,
          "high": 2
        },
        "recentGames": [
          0,
          1
        ],
        "averageAloneProbability": 0.5404
      }
    ],
    "playerRecord": {
      "picks": 2340,
      "correct": 1729,
      "accuracy": 0.7389,
      "averageConfidence": 0.7586
    }
  }
}
```

</details>

### Compare sportsbooks

`GET /v2/predictions/best-bets/compare`

Every loaded bet for a day, with each sportsbook's line and odds, the best side and
where it pays most. Best first. Questionable players are left out.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `date` | date |  | Defaults to the next day with games, from today in New York. |
| `page` | whole number | `1` | (min 1, max 100000) |
| `pageSize` | whole number | `100` | (min 1, max 500) |

**`data`:** list of [OddsComparison](#oddscomparison)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": [],
  "meta": {
    "page": 1,
    "pageSize": 1,
    "totalItems": 0,
    "totalPages": 0
  }
}
```

</details>

### List saved picks

`GET /v2/picks`

Your saved picks with their results, newest games first. Results appear after the
next data update.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `page` | whole number | `1` | (min 1, max 100000) |
| `pageSize` | whole number | `20` | (min 1, max 100) |
| `status` | `pending`, `finished` |  |  |

**`data`:** list of [SavedPick](#savedpick)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": [
    {
      "id": 3,
      "savedAt": "2026-12-25T01:14:12.694139Z",
      "match": {
        "id": 7123,
        "gameDate": "2027-01-02",
        "startsAt": "2027-01-03T01:00:00Z"
      },
      "player": {
        "id": 457,
        "name": "Shai Gilgeous-Alexander"
      },
      "team": {
        "id": 22,
        "name": "Oklahoma City Thunder",
        "shortName": "Thunder",
        "abbreviation": "OKC"
      },
      "opponent": {
        "id": 21,
        "name": "Utah Jazz",
        "shortName": "Jazz",
        "abbreviation": "UTA"
      },
      "isHome": true,
      "stat": "points",
      "pick": "over",
      "line": 30.5,
      "americanOdds": -110,
      "chance": 0.6383,
      "result": "pending",
      "actual": null,
      "profitPer100": null
    }
  ],
  "meta": {
    "page": 1,
    "pageSize": 20,
    "totalItems": 1,
    "totalPages": 1
  }
}
```

</details>

### Save a pick

`POST /v2/picks`

Write down a pick before its game starts, with the model's chance at that moment.
Saving the same pick again replaces its odds and chance. It doesn't place a bet.

**Send:** [NewPick](#newpick) as JSON

**`data`:** [SavedPick](#savedpick)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "id": 3,
    "savedAt": "2026-12-25T01:14:12.694139Z",
    "match": {
      "id": 7123,
      "gameDate": "2027-01-02",
      "startsAt": "2027-01-03T01:00:00Z"
    },
    "player": {
      "id": 457,
      "name": "Shai Gilgeous-Alexander"
    },
    "team": {
      "id": 22,
      "name": "Oklahoma City Thunder",
      "shortName": "Thunder",
      "abbreviation": "OKC"
    },
    "opponent": {
      "id": 21,
      "name": "Utah Jazz",
      "shortName": "Jazz",
      "abbreviation": "UTA"
    },
    "isHome": true,
    "stat": "points",
    "pick": "over",
    "line": 30.5,
    "americanOdds": -110,
    "chance": 0.6383,
    "result": "pending",
    "actual": null,
    "profitPer100": null
  }
}
```

</details>

### Score saved picks

`GET /v2/picks/summary`

How often your picks were right, next to what the model expected and what your odds
need. Small samples mostly show luck.

**`data`:** [PickSummary](#picksummary)

<details><summary>Example response (long lists shortened)</summary>

```json
{
  "data": {
    "saved": 1,
    "pending": 1,
    "correct": 0,
    "wrong": 0,
    "accuracy": null,
    "accuracyLow": null,
    "accuracyHigh": null,
    "expectedAccuracy": null,
    "picksWithOdds": 0,
    "breakEvenAccuracy": null,
    "accuracyWithOdds": null,
    "profitPer100": null
  }
}
```

</details>

### Delete a saved pick

`DELETE /v2/picks/{pickId}`

Remove a pick you saved by mistake. This can't be undone.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `pickId` | whole number | required |  |

The answer is empty, with status 204.

## Objects

### AnalyticsReport

| Field | Type | Meaning |
|---|---|---|
| `season` | [Season](#season) |  |
| `stage` | `regular_season`, `cup`, `play_in`, `playoffs` |  |
| `league` | [LeagueSummary](#leaguesummary) |  |
| `teams` | list of [TeamAnalytics](#teamanalytics) |  |

### Basis

| Field | Type | Meaning |
|---|---|---|
| `note` | text |  |
| `dataThrough` | date | Date of the latest result used. |
| `gamesUsed` | whole number |  |
| `trackRecord` | list of [SeasonTrackRecord](#seasontrackrecord) |  |

### BestBets

| Field | Type | Meaning |
|---|---|---|
| `gameDate` | date or null | Null if no games are coming up. |
| `availableDates` | list of date | The next 7 days with games. |
| `dataUpdatedAt` | UTC time or null | When games were last loaded. |
| `injuryReportDate` | date or null | Old injury news makes picks worse, so update if this isn't today. |
| `oddsLoadedAt` | UTC time or null | Null if no sportsbook odds are loaded for this day. |
| `cushion` | number | Taken off the model's chance before calling a bet worth considering. |
| `valueBets` | list of [ValueBet](#valuebet) | At most 10 bets the model expects to profit from, best first. Only covers the bets that odds were loaded for. |
| `winners` | list of [PredictedMatch](#predictedmatch) | Teams with at least a 60% chance, most likely first. |
| `players` | list of [BestPlayerBet](#bestplayerbet) | At most 10, one per player. |
| `playerRecord` | [PickRecord](#pickrecord) | How past days' player lists did, with the season average as the line. |

### BestPlayerBet

| Field | Type | Meaning |
|---|---|---|
| `stat` | `points`, `rebounds`, `assists`, `threes`, `steals`, `blocks`, `turnovers`, `fieldGoals`, `freeThrows`, `pointsReboundsAssists`, `pointsRebounds`, `pointsAssists`, `reboundsAssists`, `stealsBlocks` |  |
| `player` | [PlayerRef](#playerref) |  |
| `match` | [MatchRef](#matchref) |  |
| `team` | [TeamRef](#teamref) |  |
| `opponent` | [TeamRef](#teamref) |  |
| `isHome` | true/false |  |
| `projection` | number | The expected average. |
| `seasonAverage` | number |  |
| `seasonGames` | whole number | Sample size: the player's games this season. |
| `line` | number | Just above the player's season average. It isn't a bookmaker's line. |
| `pick` | `over`, `under` | The more likely side of the line. |
| `confidence` | number | The picked side's chance, 0.5 to 1. |
| `overProbability` | number |  |
| `underProbability` | number |  |
| `reasons` | list of [Reason](#reason) | Biggest first, and only those of 2% or more. Multiplied together, all effects lead from the average to the projection. Empty for averages under 0.5. |
| `recentMinutes` | number or null | Expected minutes, mostly from the last 5 or so games. |
| `seasonMinutes` | number or null | Minutes a game this season. |
| `isQuestionable` | true/false | On the injury report, but may play. |
| `likelyRange` | [StatRange](#statrange) | Where the player lands at least 8 times out of 10. |
| `recentGames` | list of whole number | The stat in the last 10 games, newest first. |
| `averageAloneProbability` | number | The same pick's chance if all you knew was the season average. The list puts the biggest differences first. |

### CalibrationGroup

Games given similar chances. A good model has predicted close to actual.

| Field | Type | Meaning |
|---|---|---|
| `probabilityFrom` | number |  |
| `probabilityTo` | number |  |
| `games` | whole number |  |
| `averagePredicted` | number |  |
| `actualWinRate` | number |  |

### CheckedMatch

| Field | Type | Meaning |
|---|---|---|
| `id` | whole number |  |
| `sport` | text |  |
| `competition` | [Competition](#competition) |  |
| `season` | [Season](#season) |  |
| `stage` | `regular_season`, `cup`, `play_in`, `playoffs` |  |
| `status` | `scheduled`, `live`, `finished`, `postponed`, `canceled`, `unknown` |  |
| `gameDate` | date | The match day where the league plays (US Eastern for the NBA). Group a schedule by this. |
| `startsAt` | UTC time or null | Exact start in UTC. Convert it to the viewer's time zone. Null if not known. |
| `home` | [MatchTeam](#matchteam) |  |
| `away` | [MatchTeam](#matchteam) |  |
| `winner` | `home`, `away` or null | Null until the match is finished. |
| `prediction` | [CheckedPrediction](#checkedprediction) |  |

### CheckedPlayerStat

| Field | Type | Meaning |
|---|---|---|
| `stat` | `points`, `rebounds`, `assists`, `threes`, `steals`, `blocks`, `turnovers`, `fieldGoals`, `freeThrows`, `pointsReboundsAssists`, `pointsRebounds`, `pointsAssists`, `reboundsAssists`, `stealsBlocks` |  |
| `player` | [PlayerRef](#playerref) |  |
| `match` | [MatchRef](#matchref) |  |
| `team` | [TeamRef](#teamref) |  |
| `opponent` | [TeamRef](#teamref) |  |
| `isHome` | true/false |  |
| `projection` | number | The expected average. |
| `seasonAverage` | number |  |
| `seasonGames` | whole number | Sample size: the player's games this season. |
| `line` | number | Just above the player's season average. It isn't a bookmaker's line. |
| `pick` | `over`, `under` | The more likely side of the line. |
| `confidence` | number | The picked side's chance, 0.5 to 1. |
| `overProbability` | number |  |
| `underProbability` | number |  |
| `actual` | whole number |  |
| `wasCorrect` | true/false |  |

### CheckedPrediction

A prediction made before a game, compared with its result.

| Field | Type | Meaning |
|---|---|---|
| `pick` | `home`, `away` |  |
| `confidence` | number | The picked team's chance, 0.5 to 1. |
| `homeWinProbability` | number |  |
| `awayWinProbability` | number |  |
| `wasCorrect` | true/false |  |

### Competition

| Field | Type | Meaning |
|---|---|---|
| `id` | text |  |
| `name` | text |  |

### ConferenceStandings

| Field | Type | Meaning |
|---|---|---|
| `name` | text or null |  |
| `teams` | list of [StandingRow](#standingrow) |  |

### ConfidenceGroup

How often picks with similar confidence were right.

| Field | Type | Meaning |
|---|---|---|
| `confidenceFrom` | number |  |
| `confidenceTo` | number |  |
| `games` | whole number | Sample size. |
| `correct` | whole number |  |
| `accuracy` | number |  |
| `averageConfidence` | number | A well-judged model has this close to accuracy. |

### DayRoster

| Field | Type | Meaning |
|---|---|---|
| `gameDate` | date |  |
| `players` | list of [RosterPlayer](#rosterplayer) | Regulars in games that haven't started, most minutes first. |

### FormGame

One recent game, seen from one team's side.

| Field | Type | Meaning |
|---|---|---|
| `matchId` | whole number |  |
| `gameDate` | date |  |
| `opponent` | [TeamRef](#teamref) |  |
| `isHome` | true/false |  |
| `teamScore` | whole number |  |
| `opponentScore` | whole number |  |
| `result` | `win`, `loss` |  |

### GameLineup

| Field | Type | Meaning |
|---|---|---|
| `match` | [PredictedMatch](#predictedmatch) | Its win chances include your changes. |
| `homeWinProbabilityBefore` | number | The home team's chance without your changes. |
| `roster` | list of [LineupPlayer](#lineupplayer) | Both teams' regulars, most minutes first. |
| `picks` | list of [LineupPick](#lineuppick) |  |

### HeadToHead

Earlier meetings in the loaded seasons. Wins are for today's home and away teams, wherever those games were played.

| Field | Type | Meaning |
|---|---|---|
| `gamesPlayed` | whole number |  |
| `homeWins` | whole number |  |
| `awayWins` | whole number |  |
| `recentMatches` | list of [MatchSummary](#matchsummary) | Up to 5, newest first. |

### HomePage

| Field | Type | Meaning |
|---|---|---|
| `season` | [Season](#season) |  |
| `dataUpdatedAt` | UTC time | When results were last loaded. |
| `latestResults` | list of [MatchSummary](#matchsummary) | Newest first. |
| `upcomingMatches` | list of [PredictedMatch](#predictedmatch) | Soonest first. |
| `predictionBasis` | [Basis](#basis) |  |
| `standings` | list of [ConferenceStandings](#conferencestandings) |  |

### LeagueSummary

| Field | Type | Meaning |
|---|---|---|
| `gamesPlayed` | whole number |  |
| `pointsPerTeamPerGame` | number or null |  |
| `homeWinRate` | number or null |  |

### LineupPick

| Field | Type | Meaning |
|---|---|---|
| `stat` | `points`, `rebounds`, `assists`, `threes`, `steals`, `blocks`, `turnovers`, `fieldGoals`, `freeThrows`, `pointsReboundsAssists`, `pointsRebounds`, `pointsAssists`, `reboundsAssists`, `stealsBlocks` |  |
| `player` | [PlayerRef](#playerref) |  |
| `match` | [MatchRef](#matchref) |  |
| `team` | [TeamRef](#teamref) |  |
| `opponent` | [TeamRef](#teamref) |  |
| `isHome` | true/false |  |
| `projection` | number | The expected average. |
| `seasonAverage` | number |  |
| `seasonGames` | whole number | Sample size: the player's games this season. |
| `line` | number | Just above the player's season average. It isn't a bookmaker's line. |
| `pick` | `over`, `under` | The more likely side of the line. |
| `confidence` | number | The picked side's chance, 0.5 to 1. |
| `overProbability` | number |  |
| `underProbability` | number |  |
| `reasons` | list of [Reason](#reason) | Biggest first, and only those of 2% or more. Multiplied together, all effects lead from the average to the projection. Empty for averages under 0.5. |
| `recentMinutes` | number or null | Expected minutes, mostly from the last 5 or so games. |
| `seasonMinutes` | number or null | Minutes a game this season. |
| `isQuestionable` | true/false | On the injury report, but may play. |
| `likelyRange` | [StatRange](#statrange) | Where the player lands at least 8 times out of 10. |
| `recentGames` | list of whole number | The stat in the last 10 games, newest first. |
| `averageAloneProbability` | number | The same pick's chance if all you knew was the season average. The list puts the biggest differences first. |
| `projectionBefore` | number | The projection without your changes. |
| `isStrong` | true/false | Meets the same rules as the day's best picks. |

### LineupPlayer

| Field | Type | Meaning |
|---|---|---|
| `player` | [PlayerRef](#playerref) |  |
| `team` | [TeamRef](#teamref) |  |
| `usualMinutes` | number |  |
| `status` | `playing`, `questionable`, `out` |  |
| `missProbability` | number | From the injury report and recent absences, or 0 or 1 if you said. |

### MatchAbsences

Injured and suspended players, most-used first. Only for matches in the next 14 days, and empty if nobody is listed or no report is loaded.

| Field | Type | Meaning |
|---|---|---|
| `home` | list of [PlayerAbsence](#playerabsence) |  |
| `away` | list of [PlayerAbsence](#playerabsence) |  |

### MatchDetail

| Field | Type | Meaning |
|---|---|---|
| `id` | whole number |  |
| `sport` | text |  |
| `competition` | [Competition](#competition) |  |
| `season` | [Season](#season) |  |
| `stage` | `regular_season`, `cup`, `play_in`, `playoffs` |  |
| `status` | `scheduled`, `live`, `finished`, `postponed`, `canceled`, `unknown` |  |
| `gameDate` | date | The match day where the league plays (US Eastern for the NBA). Group a schedule by this. |
| `startsAt` | UTC time or null | Exact start in UTC. Convert it to the viewer's time zone. Null if not known. |
| `home` | [MatchTeam](#matchteam) |  |
| `away` | [MatchTeam](#matchteam) |  |
| `winner` | `home`, `away` or null | Null until the match is finished. |
| `form` | [MatchForm](#matchform) | Each team's last 5 games before this match, newest first. |
| `headToHead` | [HeadToHead](#headtohead) |  |
| `prediction` | [Prediction](#prediction) or null | Only for scheduled matches. |
| `predictionBasis` | [Basis](#basis) or null |  |
| `absences` | [MatchAbsences](#matchabsences) or null | Only for scheduled matches. |

### MatchForm

| Field | Type | Meaning |
|---|---|---|
| `home` | list of [FormGame](#formgame) |  |
| `away` | list of [FormGame](#formgame) |  |

### MatchRef

| Field | Type | Meaning |
|---|---|---|
| `id` | whole number |  |
| `gameDate` | date |  |
| `startsAt` | UTC time or null |  |

### MatchSummary

| Field | Type | Meaning |
|---|---|---|
| `id` | whole number |  |
| `sport` | text |  |
| `competition` | [Competition](#competition) |  |
| `season` | [Season](#season) |  |
| `stage` | `regular_season`, `cup`, `play_in`, `playoffs` |  |
| `status` | `scheduled`, `live`, `finished`, `postponed`, `canceled`, `unknown` |  |
| `gameDate` | date | The match day where the league plays (US Eastern for the NBA). Group a schedule by this. |
| `startsAt` | UTC time or null | Exact start in UTC. Convert it to the viewer's time zone. Null if not known. |
| `home` | [MatchTeam](#matchteam) |  |
| `away` | [MatchTeam](#matchteam) |  |
| `winner` | `home`, `away` or null | Null until the match is finished. |

### MatchTeam

| Field | Type | Meaning |
|---|---|---|
| `id` | whole number |  |
| `name` | text |  |
| `shortName` | text |  |
| `abbreviation` | text |  |
| `score` | whole number or null | Null until the match is finished. |

### Matchup

| Field | Type | Meaning |
|---|---|---|
| `home` | [TeamRef](#teamref) |  |
| `away` | [TeamRef](#teamref) |  |
| `isNeutralVenue` | true/false |  |
| `prediction` | [Prediction](#prediction) |  |
| `predictionBasis` | [Basis](#basis) |  |

### ModelEvaluation

| Field | Type | Meaning |
|---|---|---|
| `season` | [Season](#season) |  |
| `gamesTested` | whole number |  |
| `model` | [ModelScores](#modelscores) |  |
| `baseline` | [ModelScores](#modelscores) | Giving every home team the same chance. |
| `calibration` | list of [CalibrationGroup](#calibrationgroup) |  |

### ModelInfo

| Field | Type | Meaning |
|---|---|---|
| `method` | text |  |
| `settings` | [ModelSettings](#modelsettings) |  |
| `warmUpSeason` | [Season](#season) | Used only to build the first ratings. |
| `tuningSeasons` | list of [Season](#season) | Used to choose the settings. |
| `evaluations` | list of [ModelEvaluation](#modelevaluation) | Seasons that played no part in choosing the settings. |

### ModelScores

| Field | Type | Meaning |
|---|---|---|
| `accuracy` | number |  |
| `logLoss` | number | Lower is better. Always saying 50% scores 0.693. |
| `brierScore` | number | Lower is better. Always saying 50% scores 0.25. |

### ModelSettings

| Field | Type | Meaning |
|---|---|---|
| `kFactor` | number | How far one game can move a rating. |
| `homeAdvantage` | number | Rating points added for the home team. |
| `seasonCarryover` | number | Share of the gap from average kept between seasons. |
| `usesMarginOfVictory` | true/false |  |
| `lineupWeight` | number | Rating points for each point of lineup quality above a team's usual, using only what is known before a match. 0 means players are ignored. |
| `lineupLearningWeight` | number | The same, when learning from a result, using who really played. |

### NewPick

A pick on who wins needs only matchId and side. A player pick needs them all.

| Field | Type | Meaning |
|---|---|---|
| `matchId` | whole number |  |
| `side` | `home`, `away`, `over`, `under` |  |
| `playerId` | whole number or null |  |
| `stat` | `points`, `rebounds`, `assists`, `threes`, `steals`, `blocks`, `turnovers`, `fieldGoals`, `freeThrows`, `pointsReboundsAssists`, `pointsRebounds`, `pointsAssists`, `reboundsAssists`, `stealsBlocks` or null |  |
| `line` | number or null | The sportsbook's line. |
| `americanOdds` | whole number or null | Such as -110 or 150. Needed for profit. |
| `out` | list of whole number | Players you know are out. |
| `playing` | list of whole number | Players you know are playing. |

### OddsComparison

| Field | Type | Meaning |
|---|---|---|
| `bet` | [ValueBet](#valuebet) | The best side, line and site, even if it's a skip. |
| `sites` | list of [SiteOdds](#siteodds) |  |

### PageMeta

| Field | Type | Meaning |
|---|---|---|
| `page` | whole number |  |
| `pageSize` | whole number |  |
| `totalItems` | whole number | Matching items across all pages. |
| `totalPages` | whole number |  |

### Performance

| Field | Type | Meaning |
|---|---|---|
| `availableSeasons` | list of [Season](#season) | Seasons that can be checked fairly, because they weren't used to choose the model's settings. |
| `gamesTested` | whole number | Sample size. |
| `correct` | whole number |  |
| `accuracy` | number or null | 0 to 1. Null if no games match. |
| `homeTeamAccuracy` | number or null | Score from always picking the home team, for comparison. |
| `byConfidence` | list of [ConfidenceGroup](#confidencegroup) |  |

### PickRecord

| Field | Type | Meaning |
|---|---|---|
| `picks` | whole number | Sample size. |
| `correct` | whole number |  |
| `accuracy` | number or null |  |
| `averageConfidence` | number or null | What the model expected. |

### PickSummary

How your picks did. Pushes and voids don't count as right or wrong.

| Field | Type | Meaning |
|---|---|---|
| `saved` | whole number |  |
| `pending` | whole number |  |
| `correct` | whole number |  |
| `wrong` | whole number |  |
| `accuracy` | number or null |  |
| `accuracyLow` | number or null | With so few or many picks, the true rate is probably between these two. |
| `accuracyHigh` | number or null |  |
| `expectedAccuracy` | number or null | The model's average chance for the same picks. |
| `picksWithOdds` | whole number | Finished picks that have odds. |
| `breakEvenAccuracy` | number or null | How often picks at your odds must be right to not lose money. |
| `accuracyWithOdds` | number or null | Compare this with breakEvenAccuracy, as it covers the same picks. |
| `profitPer100` | number or null | Average profit per pick from betting 100 on each. |

### PlayerAbsence

| Field | Type | Meaning |
|---|---|---|
| `playerName` | text |  |
| `status` | `out`, `questionable` | The prediction expects questionable players to play. |
| `reason` | text or null | Such as the injured body part. |
| `usualMinutes` | number | Average minutes when they play. |
| `reportDate` | date | The morning of the injury report. |

### PlayerRef

| Field | Type | Meaning |
|---|---|---|
| `id` | whole number |  |
| `name` | text |  |

### PredictedMatch

| Field | Type | Meaning |
|---|---|---|
| `id` | whole number |  |
| `sport` | text |  |
| `competition` | [Competition](#competition) |  |
| `season` | [Season](#season) |  |
| `stage` | `regular_season`, `cup`, `play_in`, `playoffs` |  |
| `status` | `scheduled`, `live`, `finished`, `postponed`, `canceled`, `unknown` |  |
| `gameDate` | date | The match day where the league plays (US Eastern for the NBA). Group a schedule by this. |
| `startsAt` | UTC time or null | Exact start in UTC. Convert it to the viewer's time zone. Null if not known. |
| `home` | [MatchTeam](#matchteam) |  |
| `away` | [MatchTeam](#matchteam) |  |
| `winner` | `home`, `away` or null | Null until the match is finished. |
| `prediction` | [Prediction](#prediction) |  |
| `absences` | [MatchAbsences](#matchabsences) |  |

### Prediction

An estimate for one match. Show predictionBasis near it.

| Field | Type | Meaning |
|---|---|---|
| `pick` | `home`, `away` | The team more likely to win. |
| `confidence` | number | The picked team's chance, 0.5 to 1. |
| `homeWinProbability` | number | 0 to 1. |
| `awayWinProbability` | number | 0 to 1. |
| `homeFairDecimalOdds` | number | Odds with no bookmaker's margin. |
| `awayFairDecimalOdds` | number |  |
| `homeFairAmericanOdds` | whole number |  |
| `awayFairAmericanOdds` | whole number |  |
| `homeRating` | number | Team strength. The average is 1500. |
| `awayRating` | number |  |
| `homeGamesUsed` | whole number | Sample size: the team's past games. |
| `awayGamesUsed` | whole number |  |

### Reason

One thing that moves a projection away from the season average.

| Field | Type | Meaning |
|---|---|---|
| `factor` | `form`, `teammates`, `opponent`, `home`, `rest` | form is everything the others don't cover, mostly the player's minutes and stats lately. home is whether the game is at home or away. |
| `effect` | number | 0.1 raises the projection by 10%, -0.1 lowers it. |

### Record

| Field | Type | Meaning |
|---|---|---|
| `wins` | whole number |  |
| `losses` | whole number |  |
| `gamesPlayed` | whole number |  |
| `winRate` | number or null | 0 to 1. Null if no games were played. |

### RosterPlayer

| Field | Type | Meaning |
|---|---|---|
| `player` | [PlayerRef](#playerref) |  |
| `team` | [TeamRef](#teamref) |  |
| `usualMinutes` | number |  |
| `status` | `playing`, `questionable`, `out` |  |
| `missProbability` | number | From the injury report and recent absences, or 0 or 1 if you said. |
| `matchId` | whole number |  |

### SavedPick

| Field | Type | Meaning |
|---|---|---|
| `id` | whole number |  |
| `savedAt` | UTC time |  |
| `match` | [MatchRef](#matchref) |  |
| `player` | [PlayerRef](#playerref) or null | Null for a pick on who wins. |
| `team` | [TeamRef](#teamref) | The player's team, or the team picked to win. |
| `opponent` | [TeamRef](#teamref) |  |
| `isHome` | true/false |  |
| `stat` | `points`, `rebounds`, `assists`, `threes`, `steals`, `blocks`, `turnovers`, `fieldGoals`, `freeThrows`, `pointsReboundsAssists`, `pointsRebounds`, `pointsAssists`, `reboundsAssists`, `stealsBlocks` or null |  |
| `pick` | `win`, `over`, `under` |  |
| `line` | number or null |  |
| `americanOdds` | whole number or null |  |
| `chance` | number | The model's chance when you saved it. |
| `result` | `pending`, `won`, `lost`, `push`, `void` | push: exactly on the line. void: the player didn't play. |
| `actual` | whole number or null | What the player really got. |
| `profitPer100` | number or null | From a bet of 100. Null without odds, or until the game is finished. |

### Scoring

| Field | Type | Meaning |
|---|---|---|
| `pointsPerGame` | number or null |  |
| `pointsAllowedPerGame` | number or null |  |
| `averagePointDifference` | number or null |  |

### Season

| Field | Type | Meaning |
|---|---|---|
| `year` | whole number | The year it started. Use this in the season parameter. |
| `label` | text | For display, such as "2024-25". |

### SeasonTrackRecord

| Field | Type | Meaning |
|---|---|---|
| `season` | [Season](#season) |  |
| `gamesTested` | whole number | Sample size. |
| `accuracy` | number | Share of winners picked correctly, 0 to 1. |
| `baselineAccuracy` | number | The same, always picking the home team. |

### SiteOdds

American odds at one sportsbook. Null for sides that don't apply or aren't offered.

| Field | Type | Meaning |
|---|---|---|
| `bookmaker` | text |  |
| `line` | number or null |  |
| `overOdds` | whole number or null |  |
| `underOdds` | whole number or null |  |
| `homeOdds` | whole number or null |  |
| `awayOdds` | whole number or null |  |

### StandingRow

| Field | Type | Meaning |
|---|---|---|
| `rank` | whole number |  |
| `team` | [TeamRef](#teamref) |  |
| `wins` | whole number |  |
| `losses` | whole number |  |
| `winRate` | number |  |
| `gamesBehind` | number |  |
| `lastTen` | [WinsLosses](#winslosses) |  |
| `streak` | [Streak](#streak) |  |
| `averagePointDifference` | number |  |

### Standings

| Field | Type | Meaning |
|---|---|---|
| `season` | [Season](#season) |  |
| `conferences` | list of [ConferenceStandings](#conferencestandings) |  |

### StatLine

The chances for a line you choose.

| Field | Type | Meaning |
|---|---|---|
| `stat` | `points`, `rebounds`, `assists`, `threes`, `steals`, `blocks`, `turnovers`, `fieldGoals`, `freeThrows`, `pointsReboundsAssists`, `pointsRebounds`, `pointsAssists`, `reboundsAssists`, `stealsBlocks` |  |
| `line` | number |  |
| `pick` | `over`, `under` |  |
| `overProbability` | number |  |
| `underProbability` | number |  |
| `tieProbability` | number | Exactly the line. 0 for lines ending in .5, which can't tie. |
| `projection` | number |  |

### StatPerformance

| Field | Type | Meaning |
|---|---|---|
| `stat` | `points`, `rebounds`, `assists`, `threes`, `steals`, `blocks`, `turnovers`, `fieldGoals`, `freeThrows`, `pointsReboundsAssists`, `pointsRebounds`, `pointsAssists`, `reboundsAssists`, `stealsBlocks` |  |
| `predictionsTested` | whole number | Sample size: one per player per game. |
| `correct` | whole number |  |
| `accuracy` | number | How often the pick was right, using a line at the season average. |
| `simpleAccuracy` | number | How often you'd be right by always choosing the same side, whichever was right more often. Compare accuracy with this. |
| `averageMiss` | number | How far off projections were, on average. |
| `seasonAverageMiss` | number | The same if you just use the season average, for comparison. |
| `byConfidence` | list of [ConfidenceGroup](#confidencegroup) |  |

### StatRange

| Field | Type | Meaning |
|---|---|---|
| `low` | whole number |  |
| `high` | whole number |  |

### StatsPerformance

| Field | Type | Meaning |
|---|---|---|
| `availableSeasons` | list of [Season](#season) | Seasons that weren't used to choose the settings. |
| `stats` | list of [StatPerformance](#statperformance) |  |

### Streak

| Field | Type | Meaning |
|---|---|---|
| `result` | `win`, `loss` |  |
| `length` | whole number |  |

### TeamAnalytics

| Field | Type | Meaning |
|---|---|---|
| `team` | [TeamRef](#teamref) |  |
| `conference` | text or null |  |
| `record` | [Record](#record) |  |
| `pointsPerGame` | number |  |
| `pointsAllowedPerGame` | number |  |
| `averagePointDifference` | number |  |
| `homeWinRate` | number or null |  |
| `awayWinRate` | number or null |  |
| `lastTen` | [WinsLosses](#winslosses) |  |
| `streak` | [Streak](#streak) |  |
| `currentRating` | number |  |

### TeamOverview

| Field | Type | Meaning |
|---|---|---|
| `id` | whole number |  |
| `name` | text |  |
| `shortName` | text |  |
| `abbreviation` | text |  |
| `city` | text |  |
| `conference` | text or null |  |
| `division` | text or null |  |

### TeamProfile

| Field | Type | Meaning |
|---|---|---|
| `id` | whole number |  |
| `name` | text |  |
| `shortName` | text |  |
| `abbreviation` | text |  |
| `city` | text |  |
| `conference` | text or null |  |
| `division` | text or null |  |
| `sport` | text |  |
| `competition` | [Competition](#competition) |  |
| `season` | [Season](#season) | The season the statistics below are for. |
| `record` | [Record](#record) | Regular season only, like all statistics here. |
| `homeRecord` | [Record](#record) |  |
| `awayRecord` | [Record](#record) |  |
| `scoring` | [Scoring](#scoring) |  |
| `streak` | [Streak](#streak) or null |  |
| `currentRating` | number | Strength after the latest loaded result, whichever season you asked for. |
| `recentForm` | list of [FormGame](#formgame) | Last 5 games of the season, playoffs included, newest first. |
| `nextMatch` | [MatchSummary](#matchsummary) or null |  |

### TeamRef

The few details needed wherever a team is mentioned.

| Field | Type | Meaning |
|---|---|---|
| `id` | whole number |  |
| `name` | text |  |
| `shortName` | text |  |
| `abbreviation` | text |  |

### UpcomingPlayerStat

| Field | Type | Meaning |
|---|---|---|
| `stat` | `points`, `rebounds`, `assists`, `threes`, `steals`, `blocks`, `turnovers`, `fieldGoals`, `freeThrows`, `pointsReboundsAssists`, `pointsRebounds`, `pointsAssists`, `reboundsAssists`, `stealsBlocks` |  |
| `player` | [PlayerRef](#playerref) |  |
| `match` | [MatchRef](#matchref) |  |
| `team` | [TeamRef](#teamref) |  |
| `opponent` | [TeamRef](#teamref) |  |
| `isHome` | true/false |  |
| `projection` | number | The expected average. |
| `seasonAverage` | number |  |
| `seasonGames` | whole number | Sample size: the player's games this season. |
| `line` | number | Just above the player's season average. It isn't a bookmaker's line. |
| `pick` | `over`, `under` | The more likely side of the line. |
| `confidence` | number | The picked side's chance, 0.5 to 1. |
| `overProbability` | number |  |
| `underProbability` | number |  |
| `reasons` | list of [Reason](#reason) | Biggest first, and only those of 2% or more. Multiplied together, all effects lead from the average to the projection. Empty for averages under 0.5. |
| `recentMinutes` | number or null | Expected minutes, mostly from the last 5 or so games. |
| `seasonMinutes` | number or null | Minutes a game this season. |
| `isQuestionable` | true/false | On the injury report, but may play. |
| `likelyRange` | [StatRange](#statrange) | Where the player lands at least 8 times out of 10. |
| `recentGames` | list of whole number | The stat in the last 10 games, newest first. |

### ValueBet

A bet at the best sportsbook price found.

| Field | Type | Meaning |
|---|---|---|
| `match` | [MatchRef](#matchref) |  |
| `player` | [PlayerRef](#playerref) or null | Null for bets on who wins. |
| `team` | [TeamRef](#teamref) |  |
| `opponent` | [TeamRef](#teamref) |  |
| `isHome` | true/false |  |
| `stat` | `points`, `rebounds`, `assists`, `threes`, `steals`, `blocks`, `turnovers`, `fieldGoals`, `freeThrows`, `pointsReboundsAssists`, `pointsRebounds`, `pointsAssists`, `reboundsAssists`, `stealsBlocks` or null |  |
| `pick` | `win`, `over`, `under` |  |
| `line` | number or null |  |
| `americanOdds` | whole number |  |
| `bookmaker` | text |  |
| `updatedAt` | UTC time | When the sportsbook last changed the odds. |
| `chance` | number | The model's chance of winning the bet. |
| `tieProbability` | number | Exactly the line, so the stake is returned. |
| `marketChance` | number or null | The sportsbooks' own chance, averaged, without their margin. If the model is far above it, the sportsbooks may know something it doesn't. |
| `valuePer100` | number | Average profit from betting 100, if the model's chance is right. |
| `cautiousValuePer100` | number | The same after taking the cushion off the model's chance. |
| `marketValuePer100` | number or null | The same using the sportsbooks' average chance instead of the model's. Above 0 means this site pays more than the others think it should. Null with fewer than 3 sportsbooks. |
| `verdict` | `strong`, `consider`, `close`, `skip` | "consider" if it stays profitable after the cushion, and "strong" if the other sportsbooks' prices agree. "close" only pays without the cushion. |

### WinsLosses

| Field | Type | Meaning |
|---|---|---|
| `wins` | whole number |  |
| `losses` | whole number |  |
