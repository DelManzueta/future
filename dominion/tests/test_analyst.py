import unittest
from datetime import date

from dominion.agents.analyst import observations, report
from dominion.tests.test_opportunist import fixture


class AnalystTests(unittest.TestCase):
    def test_daily_scope_and_cumulative_trade_accounting(self):
        rows = list(fixture([100]*20 + [104, 104, 105, 50, 200]))
        day = date.fromisoformat(rows[-2]["date"])
        result = report(rows, day)
        self.assertEqual(result, report(rows[:-1], day))
        self.assertIn("0 entries and 2 exits", result)
        self.assertIn("2 closed trades (0 winners)", result)
        self.assertIn("| Strategist | $10,000.00 | $0.00 |", result)
        self.assertIn("Coverage is unknown", result)

    def test_observer_scope_and_skips(self):
        day = date(2026, 1, 2)
        snap = dict(utc="2026-01-01T20:00:00-05:00", mode="live",
                    directions=[dict(decision="CANDIDATE"), dict(decision="PASS")])
        result = observations([snap, dict(snap, mode="demo"), dict(snap, skip="timing"),
                               dict(snap, utc="2026-01-03T00:00:00Z")], day)
        self.assertIn("2 live snapshots, including 1 unusable", result)
        self.assertIn("1 candidates, 1 passes", result)
        self.assertIn("no live observations", observations([], day))

    def test_requested_day_absent(self):
        with self.assertRaisesRegex(ValueError, "does not cover"):
            report(fixture([100]), date(2025, 2, 1))


if __name__ == "__main__":
    unittest.main()
