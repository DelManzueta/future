import unittest
from datetime import date, timedelta

from dominion.market_data.market_replay import SYMBOLS, CRYPTO
from dominion.agents.strategist import replay


def sample(count, rising=True):
    rows = []
    for i in range(count):
        day = date(2025, 1, 1) + timedelta(days=i)
        bars = {}
        for symbol in SYMBOLS if day.weekday() < 5 else CRYPTO:
            price = 100
            if rising and symbol == "SPY":
                price += i
            if rising and symbol == "BTC-USD" and i >= 100:
                price += 4*i
            bars[symbol] = {"open":price, "close":price}
        rows.append(dict(date=str(day), available_at=f"{day+timedelta(days=1)}T00:00:00Z", bars=bars))
    return rows


class StrategistTests(unittest.TestCase):
    def test_no_positive_momentum(self):
        result = replay(sample(140, False))
        self.assertGreater(result["decisions"], 0)
        self.assertEqual(result["fills"], 0)
        self.assertEqual(result["strategy_value"], 10000)
        self.assertLess(result["equal_weight_hold_value"], 10000)

    def test_release_rotation_and_prefix(self):
        rows = sample(150)
        ledger, prefix = [], []
        replay(rows, ledger.append)
        replay(rows[:100], prefix.append)
        self.assertEqual(prefix, ledger[:len(prefix)])
        fills = [r for r in ledger if r["kind"] != "allocation"]
        self.assertEqual([r["kind"] for r in fills], ["buy","sell","buy"])
        self.assertEqual(fills[-1]["symbol"], "BTC-USD")
        self.assertGreater(fills[-1]["date"], fills[1]["date"])
        self.assertAlmostEqual(fills[-1]["cost"], fills[1]["proceeds"])
        self.assertGreaterEqual(date.fromisoformat(fills[0]["date"]),
                                date.fromisoformat(ledger[0]["date"])+timedelta(days=2))

    def test_missing_day(self):
        rows = sample(4)
        with self.assertRaises(ValueError):
            replay(rows[:1]+rows[2:])


if __name__ == "__main__":
    unittest.main()
