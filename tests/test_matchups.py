import unittest
from datetime import datetime, date, timezone
from unittest.mock import patch

from pipeline.matchups import build_context, collect_history, TEAM_NAMES_ZH

UTC = timezone.utc

def game(eid, date_utc, a="1", h="2", away_score=100, home_score=110, *, completed=True, season_type=2, season_year=2027, competition_type="STD", state="post"):
    return {"event_id": eid, "date_utc": date_utc, "away": {"id": a, "abbrev": a, "score": away_score},
            "home": {"id": h, "abbrev": h, "score": home_score}, "completed": completed,
            "season_type": season_type, "season_year": season_year, "competition_type": competition_type,
            "status_state": state}

def prediction(g):
    return {"event_id": g["event_id"], "date_utc": g["date_utc"],
            "away": {"team": {"id": g["away"]["id"]}}, "home": {"team": {"id": g["home"]["id"]}}}

class MatchupTests(unittest.TestCase):
    def test_only_verified_current_regular_season_finals(self):
        good = game("good","2026-12-23T23:00Z")
        entries = [good, good,
            game("preseason","2026-12-23T23:00Z",season_type=1),
            game("playoffs","2026-12-23T23:00Z",season_type=3),
            game("cup","2026-12-23T23:00Z",competition_type="CC"),
            game("old","2026-12-23T23:00Z",season_year=2026),
            game("live","2026-12-23T23:00Z",completed=False),
            game("missing","2026-12-23T23:00Z",away_score=None)]
        with patch("pipeline.matchups.espn_scoreboard",side_effect=[entries,RuntimeError("unavailable")]):
            rows, coverage = collect_history(date(2026,12,23),date(2026,12,24),2027)
        self.assertEqual([r["event_id"] for r in rows],["good"])
        self.assertEqual(coverage,{"days":2,"failed_days":1})

    def test_pre_game_cutoff_and_h2h_not_postgame(self):
        target=game("target","2026-12-26T03:30Z",completed=False,state="pre")
        previous=game("prior","2026-12-24T01:00Z",a="2",h="1",away_score=98,home_score=104)
        same_day=game("same","2026-12-25T23:00Z",a="1",h="3")
        future=game("future","2026-12-27T01:00Z")
        out,featured=build_context([prediction(target)],[target],[previous,same_day,future,target],{"days":97,"failed_days":0},datetime(2026,12,26,1,0,tzinfo=UTC))
        c=out["target"]; self.assertEqual(featured,"target");self.assertEqual(c["state"],"pregame")
        self.assertEqual(c["away"]["games"],1);self.assertEqual(c["away"]["wins"],1)
        self.assertEqual(c["head_to_head"]["away_wins"],1)
        self.assertEqual(c["head_to_head"]["recent"][0]["away"],104)
        self.assertEqual(c["head_to_head"]["recent"][0]["home"],98)

    def test_completed_game_never_featured_over_pregame(self):
        final=game("done","2026-12-25T17:00Z")
        next_game=game("next","2026-12-26T03:30Z",completed=False,state="pre")
        out,featured=build_context([prediction(final),prediction(next_game)],[final,next_game],[],{"days":0,"failed_days":0},datetime(2026,12,26,1,0,tzinfo=UTC))
        self.assertEqual(featured,"next");self.assertEqual(out["done"]["state"],"final")
        self.assertEqual(out["done"]["away_score"],100)
        self.assertIsNone(out["next"]["away"]["avg_for"])

    def test_team_avatar_coverage(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1];css=(root/"static/style.css").read_text()
        self.assertEqual(len(TEAM_NAMES_ZH),30)
        for team in TEAM_NAMES_ZH:
            self.assertIn(f".avatar-{team}{{",css)
        for i in range(1,4): self.assertTrue((root/f"static/teams-0{i}.webp").is_file())

if __name__ == "__main__":
    unittest.main()
