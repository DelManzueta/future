import json
import unittest
from datetime import date,timedelta
from decimal import Decimal as D
from types import SimpleNamespace

from dominion.market_data.book_health import Book, BadBook
from dominion.market_data.market_replay import SYMBOLS
from dominion.simulation.paper_pair import Scenario
from dominion.agents.research import brief
from dominion.agents.support import CONTRACT


def fixture(bid, ask):
    return SimpleNamespace(bids={D(bid):D(1)}, asks={D(ask):D(1)},at=0)


class ResearchSupportTests(unittest.TestCase):
    def test_future_prices_excluded(self):
        start = date(2026,1,1)
        rows = [[start+timedelta(days=i),s,0,0,0,0,100+i] for i in range(70) for s in SYMBOLS]
        day = start+timedelta(days=60)
        self.assertEqual(brief(rows,day),brief([r for r in rows if r[0]<=day],day))

    def test_gap_and_duplicate(self):
        b = Book("gemini")
        msg = dict(e="depthUpdate",s="BTCUSD",U=1,u=1,b=[["10","1"]],a=[["11","2"]])
        self.assertTrue(b.apply(json.dumps(msg),0))
        self.assertFalse(b.apply(json.dumps(msg),1))
        with self.assertRaises(BadBook):
            b.apply(json.dumps(dict(msg,U=4,u=4)),2)

    def test_fees_inventory_and_leg_risk(self):
        contract = json.loads(CONTRACT.read_text())
        for missed in (False,True):
            s = Scenario(contract,150)
            books = dict(coinbase=fixture("47499","47500"),gemini=fixture("48700","48701"))
            s.observe(0,books,D("47500"))
            self.assertEqual(s.bal["coinbase"]["usd"],D(5000))
            if missed:
                books["gemini"].bids = {D(47500):D(1)}
            s.advance(150_000_000,books,500_000_000)
            if missed:
                s.advance(400_000_000,books,500_000_000)
                self.assertEqual(s.legged,1)
                self.assertEqual(s.bal["coinbase"]["btc"],0)
                self.assertLess(s.summary(D(47500))["excess_vs_hold"],0)
            else:
                self.assertEqual(s.summary(D(47500))["excess_vs_hold"],D("18.81"))
                for b in books.values():
                    b.at = 200_000_000
                s.observe(200_000_000,books,D(47500))
                self.assertEqual(s.depleted,1)
                self.assertIsNone(s.pending)
