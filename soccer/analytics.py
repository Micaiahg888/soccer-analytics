from .database import get_db


def team_metrics(fixtures, team_id):
    played = wins = draws = losses = goals_for = goals_against = 0
    for match in fixtures:
        if not match["is_final"]:
            continue
        home, away = match["team_score"], match["opponent_score"]
        scored, conceded = (home, away) if match["team_id"] == team_id else (away, home)
        played += 1
        wins += scored > conceded
        draws += scored == conceded
        losses += scored < conceded
        goals_for += scored
        goals_against += conceded

    return (
        ("Matches played", played),
        ("Record (W–D–L)", f"{wins}–{draws}–{losses}"),
        ("Goals for", goals_for),
        ("Goals against", goals_against),
        ("Win rate", f"{wins / played:.1%}" if played else "—"),
    )


def player_metrics(player_id, team_id):
    totals = get_db().execute(
        """SELECT COUNT(CASE WHEN e.minutes > 0 OR e.goals > 0 OR e.assists > 0 THEN 1 END) AS appearances,
                  COALESCE(SUM(e.minutes), 0) AS minutes,
                  COALESCE(SUM(e.goals), 0) AS goals,
                  COALESCE(SUM(e.assists), 0) AS assists
           FROM recaps r JOIN recap_entries e ON r.id = e.recap_id
           JOIN players p ON p.id = e.player_id AND p.team_id = r.team_id
           JOIN matches m ON m.id = r.match_id AND m.is_final = 1
           WHERE r.published_at IS NOT NULL AND e.player_id = ? AND r.team_id = ?""",
        (player_id, team_id),
    ).fetchone()
    minutes = totals["minutes"]
    return (
        ("Appearances", totals["appearances"]),
        ("Minutes", minutes),
        ("Goals", totals["goals"]),
        ("Assists", totals["assists"]),
        ("Goals per 90", f"{90 * totals['goals'] / minutes:.2f}" if minutes else "—"),
    )
