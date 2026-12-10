import json
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
from datetime import datetime,timedelta
from decimal import Decimal as D

from dominion.core.contracts import Quote,Policy,Intent,AGENTS
from dominion.core.fixtures import quotes
from dominion.core.store import RuntimeStore
from dominion.core.runtime import initial_state,step
from dominion.departments.audit.service import verify
from dominion.departments.evolution.service import personality,hierarchy_trial,leaderboard
from dominion.departments.portfolio.allocation import recommend
from dominion.departments.portfolio.service import position,apply_fill,total_equity
from dominion.departments.risk.service import authorize,monitor
from dominion.departments.quant_rd.service import evaluate
from dominion.departments.stocks.service import status
from dominion.__main__ import run_replay

P=Policy()
Q=list(quotes(240))

class RuntimeTests(unittest.TestCase):
    def test_integrated_fixture_and_audit(self):
        with RuntimeStore(":memory:",P,"demo") as s:
            for q in Q: s.ingest(q)
            report=s.summary()
            self.assertEqual(report["quotes"],len(Q))
            self.assertGreater(report["fills"],0)
            self.assertTrue(report["synthetic"])
            self.assertFalse(report["live_execution"])
            self.assertEqual(verify(s)["status"],"PASS")
            self.assertEqual(verify(s)["reconciled_fills"],report["fills"])
            self.assertEqual(total_equity(s.state()),D(report["equity"]))
    def test_restart_and_idempotency(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"state.db"
            with RuntimeStore(path,P,"demo") as s:
                for q in Q[:40]: s.ingest(q)
                before=s.state()
            with RuntimeStore(path,P,"demo") as s:
                self.assertEqual(s.state(),before)
                self.assertFalse(s.ingest(Q[0]))
                with self.assertRaises(ValueError): s.ingest(replace(Q[0],source="changed"))
                for q in Q[40:]: s.ingest(q)
                self.assertEqual(verify(s)["status"],"PASS")
                self.assertEqual(s.summary()["equity"],run_replay(Q,P)["equity"])
            with self.assertRaises(ValueError):
                RuntimeStore(path,replace(P,fee=D(".01")),"demo")
    def test_reject_out_of_order_and_mixed_data(self):
        with RuntimeStore(":memory:",P,"demo") as s:
            s.ingest(Q[2])
            before=s.state()
            with self.assertRaises(ValueError): s.ingest(Q[1])
            with self.assertRaises(ValueError): s.ingest(replace(Q[3],synthetic=False))
            self.assertEqual(s.state(),before)
    def test_quote_schema(self):
        for change in ({"ask":"NaN"},{"bid_size":"0"},{"at":"2025-01-01"},{"symbol":"BAD"},{"synthetic":"false"},{"bid":"1000"}):
            with self.assertRaises((ValueError,ArithmeticError)):
                Quote.parse(Q[0].record()|change)
    def test_no_same_quote_or_future_fill(self):
        state=initial_state(P)
        q=Q[5]
        intent=Intent("momentum",q.symbol,"buy",D(1),q.at,q.id,"test")
        self.assertEqual(authorize(state,intent,q,P)[1],"latency")
        future=replace(intent,created_at=Q[6].at)
        self.assertEqual(authorize(state,future,q,P)[0],0)
        state["pending"]["momentum"]=intent.record()
        events=step(state,q,P)
        self.assertFalse(any(e["kind"]=="execution" for e in events))
        events=step(state,Q[6],P)
        self.assertTrue(any(e["kind"]=="execution" for e in events))
    def test_future_suffix_cannot_change_prefix(self):
        with RuntimeStore(":memory:",P,"demo") as a, RuntimeStore(":memory:",P,"demo") as b:
            for q in Q[:50]: a.ingest(q)
            for q in Q[:80]: b.ingest(q)
            x=[r[0] for r in a.db.execute("SELECT event_hash FROM journal ORDER BY seq")]
            y=[r[0] for r in b.db.execute("SELECT event_hash FROM journal ORDER BY seq LIMIT 50")]
            self.assertEqual(x,y)
    def test_risk_cap_and_halt(self):
        state=initial_state(P); q=Q[6]
        intent=Intent("momentum",q.symbol,"buy",D(100000),Q[5].at,Q[5].id,"test")
        qty,reason=authorize(state,intent,q,P)
        self.assertEqual(reason,"approved")
        self.assertLessEqual(qty*q.ask*(1+P.fee)*(1+P.slippage),D(900)*P.max_order_pct)
        a=state["accounts"]["momentum"]
        a["cash"]="800"
        monitor(state,P)
        self.assertTrue(a["halted"])
        self.assertEqual(authorize(state,intent,q,P)[1],"halted")
    def test_shared_liquidity_not_double_counted(self):
        state=initial_state(P)
        for agent in AGENTS:
            state["pending"][agent]=Intent(agent,Q[0].symbol,"buy",D(1),Q[0].at,Q[0].id,"test").record()
        q=replace(Q[1],ask_size=D("1.2"))
        events=step(state,q,P)
        executed=[e for e in events if e["kind"]=="execution" and "qty" in e]
        self.assertTrue(executed)
        self.assertLessEqual(sum(D(e["qty"]) for e in executed),q.ask_size)
    def test_stale_portfolio_rejects_new_risk(self):
        state=initial_state(P); q=Q[20]
        old=replace(Q[0],symbol="BTC-USD")
        state["marks"]["BTC-USD"]=old.record()
        state["accounts"]["breakout"]["positions"]["BTC-USD"]={"qty":"1","cost":"100"}
        intent=Intent("momentum",q.symbol,"buy",D(1),Q[19].at,Q[19].id,"test")
        self.assertEqual(authorize(state,intent,q,P)[1],"stale_portfolio_mark")
    def test_partial_exit_reconciliation(self):
        a=initial_state(P)["accounts"]["momentum"]
        def fill(side,qty,notional,fee):
            return dict(symbol="SOL-USD",side=side,qty=qty,notional=notional,fee=fee,at=Q[0].at)
        apply_fill(a,fill("buy","2","200","2"))
        apply_fill(a,fill("sell","1","110","1"))
        self.assertEqual(position(a,"SOL-USD")["opened_at"],Q[0].at)
        apply_fill(a,fill("sell","1","90","1"))
        self.assertEqual(a["closed"],1)
        self.assertEqual(a["wins"],0)
        self.assertEqual(D(a["realized"]),D("-4"))
        self.assertEqual(D(a["cash"]),D("896"))
        self.assertEqual(a["positions"],{})
    def test_audit_detects_modified_journal(self):
        with RuntimeStore(":memory:",P,"demo") as s:
            s.ingest(Q[0])
            s.db.execute("UPDATE journal SET event_hash='modified'")
            with self.assertRaises(ValueError): verify(s)
    def test_rank_hierarchy_and_capital_proposals(self):
        self.assertEqual(personality("momentum"),personality("momentum"))
        self.assertNotEqual(personality("momentum"),personality("breakout"))
        self.assertEqual(len(personality("momentum")["weights"]),6)
        state=initial_state(P)
        rows=leaderboard(state)
        self.assertTrue(all(r["rank_level"]==0 for r in rows))
        plan=recommend(rows,P)
        self.assertEqual(sum(map(D,plan["targets"].values()))+D(plan["reserve"]),P.initial_cash)
        self.assertEqual(plan["stock_transfer"],"0")
        self.assertEqual(hierarchy_trial("a","b",0,1,29,True)["status"],"review_required")
        self.assertFalse(hierarchy_trial("a","b",0,1,30,True)["subordinate_can_rechallenge"])
        self.assertFalse(status()["execution_enabled"])
    def test_quant_heldout_stress_never_promotes(self):
        self.assertEqual(evaluate(Q[:10],run_replay)["status"],"INSUFFICIENT_EVIDENCE")
        r=evaluate(Q,run_replay)
        self.assertFalse(r["promotion_authorized"])
        self.assertTrue(r["synthetic"])
        self.assertEqual(set(r["decisions"]),set(AGENTS))
        self.assertLess(r["calibration"]["as_of"],r["holdout"]["as_of"])
