import io
import json
import unittest
from datetime import date, timedelta

from dominion.market_data.market_replay import CRYPTO
from dominion.agents.opportunist import audit


def fixture(closes):
    start = date(2025, 1, 1)
    for i, close in enumerate(closes):
        day = start + timedelta(days=i)
        bar = dict(open=close, high=close+1, low=close-1, close=close)
        yield dict(date=str(day), available_at=f"{day+timedelta(days=1)}T00:00:00Z",
                   bars={symbol: bar.copy() for symbol in CRYPTO})


def run(rows):
    output = io.StringIO()
    result = audit(rows, output)
    return result, [json.loads(line) for line in output.getvalue().splitlines()]


class OpportunistTests(unittest.TestCase):
    def test_future_move_cannot_change_earlier_proposal(self):
        seed = [100]*20 + [104]
        _, prefix = run(fixture(seed))
        self.assertEqual(len(prefix), 2)
        for ending in ([150, 60], [80, 200]):
            _, records = run(fixture(seed + ending))
            self.assertEqual(records[:2], prefix)
            self.assertTrue(all(r["date"] > "2025-01-22" for r in records[2:]))

    def test_gap_through_stop_cancels_pending(self):
        result, _ = run(fixture([100]*20 + [104, 103, 90]))
        self.assertEqual((result["canceled"], result["completed"]), (2, 0))

    def test_gap_after_entry_can_exceed_risk_budget(self):
        result, records = run(fixture([100]*20 + [104, 104, 105, 50]))
        self.assertEqual(result["completed"], 2)
        exits = [r for r in records if r["kind"] == "paper_exit"]
        self.assertTrue(all(r["net_usd"] < -10 and r["price"] < 50 for r in exits))

    def test_reject_repeated_day(self):
        first = next(fixture([100]))
        with self.assertRaises(ValueError):
            run([first, first])


if __name__ == "__main__":
    unittest.main()
