import json
import unittest
from datetime import date

from dominion.quant.quant import DAY, replay
from dominion.quant.quant_team import CONTRACT, risk_review, verify_data


class QuantTeamTests(unittest.TestCase):
    def setUp(self):
        self.rules = json.loads(CONTRACT.read_bytes())
        self.day = date(2025, 1, 6)

    def test_duplicate_candle_quarantines_input(self):
        row = [self.day, "BTC-USD", 9, 12, 8, 10, 10, 1]
        _, issues = verify_data([[row, row]], ["BTC-USD"], self.day, self.day+DAY)
        self.assertIn("duplicate", issues[0])

    def test_delayed_entry_and_drawdown_halt(self):
        rules = dict(self.rules, lookback_days=1)
        days = {}
        for i in range(-1, 9):
            price = 100 if i == -1 or i >= 3 else 200
            days[self.day+i*DAY] = dict.fromkeys(rules["universe"],(price,price))
        result = replay(days, rules, self.day, self.day+9*DAY)
        self.assertEqual(result["curve"][1]["value"], rules["starting_cash"])
        self.assertLess(result["curve"][2]["value"], rules["starting_cash"])
        self.assertEqual(result["halt_date"], str(self.day+3*DAY))
        self.assertEqual(result["positions"], [])

    def test_failed_stress_rejects_and_history_cannot_promote(self):
        winner = dict(equity=11000,cash=10000,basket=10500,bitcoin=10800,
                      days=180,rebalances=12,halt_date=None)
        self.assertEqual(risk_review(winner,winner,self.rules)[0], "FRESH_REVIEW_REQUIRED")
        self.assertEqual(risk_review(winner,dict(winner,equity=10700),self.rules)[0], "REJECTED")
        self.assertEqual(risk_review(winner,dict(winner,halt_date="2025-03-01"),self.rules)[0], "HALTED")
