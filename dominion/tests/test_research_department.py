import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timedelta
from dominion.departments.research import providers as p
from dominion.departments.research.engine import schedule, run_one, analyze
from dominion.departments.research.store import Store

AT="2026-01-01T12:00:00+00:00"
LATER="2026-01-01T12:01:00+00:00"
RAW=dict(open="100",last="104",low="99",high="105",volume="20")

class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=Store(Path(self.tmp.name)/"test.sqlite")
        self.addCleanup(self.store.close)
    def test_scheduler_is_idempotent(self):
        schedule(self.store,AT)
        schedule(self.store,AT)
        self.assertEqual(self.store.db.execute("SELECT count(*) FROM jobs").fetchone()[0],6)
    def test_event_investigation_and_report(self):
        self.store.enqueue("m","market",AT)
        row=p.market_record("SOL-USD",RAW,AT,True)
        clock=lambda:LATER
        while run_one(self.store,clock=clock,collectors={"market":lambda:([row],[])}):
            pass
        report=self.store.latest_report()
        self.assertTrue(report["synthetic"])
        self.assertFalse(report["trade_authorized"])
        self.assertEqual(report["hypotheses"][0]["evidence_ids"],[row["id"]])
        self.assertEqual(report["stage"],"validated_structure")
    def test_future_evidence_cannot_reach_agent(self):
        row=p.market_record("SOL-USD",RAW,LATER)
        self.store.enqueue("m","market",AT)
        job=self.store.claim(AT)
        with self.assertRaises(ValueError):
            self.store.finish(job,AT,[row])
        self.store.finish(job,LATER,[row])
        self.assertEqual(self.store.read(AT),[])
        self.assertEqual(analyze([row],AT,{})["hypotheses"],[])
    def test_lease_recovery_and_stale_worker(self):
        self.store.enqueue("m","market",AT)
        first=self.store.claim(AT)
        after=(datetime.fromisoformat(AT)+timedelta(minutes=11)).isoformat()
        next_job=self.store.claim(after)
        with self.assertRaises(ValueError):
            self.store.finish(first,after)
        self.store.finish(next_job,after)
        self.assertIsNone(self.store.claim(after))
    def test_market_validation(self):
        with self.assertRaises(ValueError):
            p.market_record("SOL-USD",dict(RAW,low="200"),AT)
    def test_social_dedup_and_future(self):
        file=Path(self.tmp.name)/"social.jsonl"
        row=dict(platform="reddit",symbol="SOL-USD",id="1",text="bullish rally",published_at=AT)
        file.write_text("\n".join(json.dumps(x) for x in [row,row,dict(row,id="2",published_at="2026-01-02T00:00:00Z")]))
        records,errors=p.social(file,LATER)
        self.assertEqual(records[0]["payload"]["sample_count"],1)
        self.assertEqual(records[0]["payload"]["positive"],1)
        self.assertTrue(errors)
        self.assertNotIn("bullish",json.dumps(records))
    def test_failed_provider_visible(self):
        self.store.enqueue("m","market",AT)
        run_one(self.store,clock=lambda:AT,collectors={"market":lambda:([],["unavailable"])})
        self.assertEqual(self.store.coverage(AT)["market"]["issues"],["unavailable"])
        self.assertEqual(self.store.db.execute("SELECT status FROM jobs").fetchone()[0],"failed")
    def test_rss_future_and_publisher(self):
        data=b'<rss><channel><item><title>Policy</title><link>https://www.federalreserve.gov/a.htm</link><pubDate>Thu, 01 Jan 2026 11:00:00 GMT</pubDate></item><item><title>Future</title><link>https://www.federalreserve.gov/b.htm</link><pubDate>Fri, 02 Jan 2026 11:00:00 GMT</pubDate></item></channel></rss>'
        rows,errors=p.parse_rss(data,AT)
        self.assertEqual(len(rows),1)
        self.assertTrue(errors)
        self.assertEqual(rows[0]["publisher"],"federal_reserve")

    def test_market_freshness_and_snapshot_identity(self):
        a=p.market_record("SOL-USD",RAW,AT)
        b=p.market_record("SOL-USD",RAW,LATER)
        self.assertNotEqual(a["id"],b["id"])
        report=analyze([a,b],LATER,{})
        self.assertEqual(report["market"][0]["evidence_id"],b["id"])
        stale=(datetime.fromisoformat(LATER)+timedelta(minutes=16)).isoformat()
        self.assertEqual(analyze([a,b],stale,{})["market_symbols"],[])
    def test_real_reports_inbox_and_synthetic_exclusion(self):
        for synthetic in (False,True):
            self.store.enqueue("market:"+str(synthetic),"market",AT)
            row=p.market_record("SOL-USD",RAW,AT,synthetic)
            while run_one(self.store,clock=lambda:LATER,collectors={"market":lambda:([row],[])}):
                pass
        for recipient in ("crypto","stocks"):
            reports=self.store.inbox(recipient,LATER)
            self.assertEqual(len(reports),1)
            self.assertFalse(reports[0]["report"]["synthetic"])
            self.assertEqual(self.store.inbox(recipient,AT),[])
