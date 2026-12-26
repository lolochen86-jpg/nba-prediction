"""Read-only historical context for the home page; never alters forecasting inputs."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .sources import espn_scoreboard

ET = ZoneInfo("America/New_York")


def utc_date(value):
    try:
        d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return d.astimezone(timezone.utc) if d.tzinfo else None
    except (TypeError, ValueError):
        return None


def collect_history(start, end, season):
    """Reuse the existing ESPN daily cache; keep only current-season official finals."""
    history, failed, total = {}, 0, 0
    d = start
    while d <= end:
        total += 1
        try:
            games = espn_scoreboard(d.strftime("%Y%m%d"), ttl=600 if (end - d).days <= 3 else 30 * 86400)
        except Exception:
            failed += 1
            d += timedelta(days=1)
            continue
        for game in games:
            if (game.get("event_id") and game.get("completed")
                    and game.get("season_type") == 2 and game.get("season_year") == season
                    and game.get("competition_type") != "CC"  # NBA Cup title game is not a regular-season result
                    and utc_date(game.get("date_utc"))
                    and all(isinstance(game[s].get("score"), int) for s in ("away", "home"))
                    and game["away"]["score"] != game["home"]["score"]):
                history[game["event_id"]] = game
        d += timedelta(days=1)
    return list(history.values()), {"days": total, "failed_days": failed}


def scores_for(game, team_id):
    own, other = (game["away"], game["home"]) if game["away"]["id"] == team_id else (game["home"], game["away"])
    return own["score"], other["score"], other.get("abbrev")


def team_form(past, team_id, n=5):
    recent = [g for g in past if team_id in (g["away"]["id"], g["home"]["id"])][:n]
    rows = []
    for game in recent:
        own, other, opponent = scores_for(game, team_id)
        rows.append({"date": utc_date(game["date_utc"]).astimezone(ET).date().isoformat(),
                     "opponent": opponent, "for": own, "against": other, "win": own > other})
    count = len(rows)
    return {"games": count, "wins": sum(r["win"] for r in rows),
            "losses": sum(not r["win"] for r in rows),
            "avg_for": round(sum(r["for"] for r in rows) / count, 1) if count else None,
            "avg_against": round(sum(r["against"] for r in rows) / count, 1) if count else None,
            "recent": rows}


def head_to_head(past, away_id, home_id):
    games = [g for g in past if {g["away"]["id"], g["home"]["id"]} == {away_id, home_id}]
    rows = []
    for game in games:
        a, h, _ = scores_for(game, away_id)
        rows.append({"date": utc_date(game["date_utc"]).astimezone(ET).date().isoformat(), "away": a, "home": h})
    return {"games": len(rows), "away_wins": sum(r["away"] > r["home"] for r in rows),
            "home_wins": sum(r["home"] > r["away"] for r in rows),
            "recent": rows[:3]}


def build_context(predictions, schedule, history, coverage, now):
    """Past data must be completed before the game's US Eastern calendar day.

    For a future game, only results already available at snapshot time may enter.
    Matchday scores never enter this historical context or alter model predictions.
    """
    by_id = {str(g["event_id"]): g for g in schedule}
    output = {}
    for p in predictions:
        eid = str(p["event_id"])
        raw = by_id.get(eid, {})
        tipoff = utc_date(p.get("date_utc"))
        cutoff_day = tipoff.astimezone(ET).date() if tipoff else now.astimezone(ET).date()
        past = sorted(
            [g for g in history if str(g["event_id"]) != eid
             and (stamp := utc_date(g.get("date_utc"))) and stamp < now
             and stamp.astimezone(ET).date() < cutoff_day],
            key=lambda g: utc_date(g["date_utc"]), reverse=True)
        a, h = str(p["away"]["team"]["id"]), str(p["home"]["team"]["id"])
        state = raw.get("status_state")
        if raw.get("completed") or state == "post":
            state = "final"
        elif state == "in":
            state = "live"
        elif (state == "pre" and tipoff and tipoff > now
              and raw.get("status") not in {"STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_CANCELLED"}):
            state = "pregame"
        else:
            state = "unknown"
        output[eid] = {
            "state": state, "cutoff_date": cutoff_day.isoformat(), "coverage": coverage,
            "away_score": (raw.get("away") or {}).get("score"),
            "home_score": (raw.get("home") or {}).get("score"),
            "away": team_form(past, a), "home": team_form(past, h),
            "head_to_head": head_to_head(past, a, h),
        }
    # Start with upcoming games; don't show recalculated post-tipoff estimates as pregame.
    featured = next((str(p["event_id"]) for p in predictions if output[str(p["event_id"])]["state"] == "pregame"), None)
    featured = featured or next((str(p["event_id"]) for p in predictions if output[str(p["event_id"])]["state"] == "live"), None)
    featured = featured or (str(predictions[-1]["event_id"]) if predictions else None)
    return output, featured

TEAM_NAMES_ZH = {
    "ATL": "老鷹", "BOS": "塞爾提克", "BKN": "籃網", "CHA": "黃蜂", "CHI": "公牛",
    "CLE": "騎士", "DAL": "獨行俠", "DEN": "金塊", "DET": "活塞", "GS": "勇士",
    "HOU": "火箭", "IND": "溜馬", "LAC": "快艇", "LAL": "湖人", "MEM": "灰熊",
    "MIA": "熱火", "MIL": "公鹿", "MIN": "灰狼", "NO": "鵜鶘", "NY": "尼克",
    "OKC": "雷霆", "ORL": "魔術", "PHI": "七六人", "PHX": "太陽", "POR": "拓荒者",
    "SAC": "國王", "SA": "馬刺", "TOR": "暴龍", "UTAH": "爵士", "WSH": "巫師",
}
