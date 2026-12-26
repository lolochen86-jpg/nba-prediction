"""Regression tests: actual prior regular-season participation, not roster-wide offsets."""
import unittest
from unittest.mock import patch

from pipeline import rookies, sources


def response(year, available, season_types=()):
    return {
        "filters": [
            {"name": "league", "value": "nba"},
            {"name": "season", "value": str(year), "options": [
                {"value": str(y)} for y in available
            ]},
        ],
        "names": ["minutes"],
        "seasonTypes": [
            {"displayName": f"{sources.season_label(y)} {kind}", "categories": [
                {"events": [{"eventId": str(i), "stats": [m]} for i, m in enumerate(minutes)]}
            ]}
            for y, kind, minutes in season_types
        ],
    }


class RookieTests(unittest.TestCase):
    def test_regular_season_evidence_not_preseason(self):
        data = {
            2027: response(2027, [2027, 2026]),
            2026: response(2026, [2027, 2026], [(2026, "Preseason", ["12"])]),
        }
        with patch("pipeline.sources.fetch_json", side_effect=lambda url, **_: data[int(url.rsplit("=", 1)[-1])]):
            self.assertEqual(sources.espn_prior_regular_seasons("1", 2027), 0)
        data[2026] = response(2026, [2027, 2026], [(2026, "Regular Season", ["0:15", "0"])])
        with patch("pipeline.sources.fetch_json", side_effect=lambda url, **_: data[int(url.rsplit("=", 1)[-1])]):
            self.assertEqual(sources.espn_prior_regular_seasons("1", 2027), 1)

    def test_source_failure_or_wrong_season_is_unknown(self):
        with patch("pipeline.sources.fetch_json", side_effect=RuntimeError("unavailable")):
            self.assertIsNone(sources.espn_prior_regular_seasons("1", 2027))
        with patch("pipeline.sources.fetch_json", return_value=response(2027, [2027, 2026])):
            self.assertIsNone(sources.espn_prior_regular_seasons("1", 2027))

    def test_two_prior_seasons_excluded(self):
        options = [2027, 2026, 2025]
        data = {2027: response(2027, options),
                2026: response(2026, options, [(2026, "Regular Season", ["10"])]),
                2025: response(2025, options, [(2025, "Regular Season", ["10"])])}
        with patch("pipeline.sources.fetch_json", side_effect=lambda url, **_: data[int(url.rsplit("=", 1)[-1])]):
            self.assertEqual(sources.espn_prior_regular_seasons("1", 2027), 2)

    def test_mixed_experience_values_are_classified_per_id(self):
        roster = {"1": [
            {"espn_id": "a", "name": "Rookie A", "exp": 0},
            {"espn_id": "b", "name": "Rookie B", "exp": 1},
            {"espn_id": "c", "name": "Sophomore C", "exp": 2},
            {"espn_id": "d", "name": "Sophomore D", "exp": 1},
            {"espn_id": "e", "name": "Unknown E", "exp": 2},
            {"espn_id": "f", "name": "Veteran F", "exp": 2},
        ]}
        stats = dict.fromkeys(("pts36", "fgm36", "fga36", "fta36", "ftm36",
            "oreb36", "dreb36", "reb36", "stl36", "ast36", "blk36", "pf36", "tov36"), 1)
        stats.update(g=5, mpg=12)
        per36 = {sources.norm_name(p["name"]): stats for p in roster["1"]}
        years = {"a": 0, "b": 0, "c": 1, "d": 1, "e": None, "f": 2}
        with patch("pipeline.rookies.espn_prior_regular_seasons", side_effect=lambda eid, season: years[eid]):
            board = rookies.build_board(roster, {}, per36, {}, with_trend=False, season=2027)
        self.assertEqual(board["counts"]["rookies"], 2)
        self.assertEqual(board["counts"]["sophomores"], 2)
        self.assertEqual(board["counts"]["year_unverified"], 1)
        self.assertEqual({p["espn_id"]: p["exp"] for p in board["combined"]}, {"a": 0, "b": 0, "c": 1, "d": 1})


if __name__ == "__main__":
    unittest.main()
