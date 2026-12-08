import copy
import csv
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from simlab.addons.trading.broker import Broker
from simlab.agents import Agents,SCHEMAS,evidence_ids,rules
from simlab.common import Invalid,Pending,read,validate,write
from simlab.config import defaults,validate_config
from simlab.data import generate,import_csv,observation,partitions,validate_dataset
from simlab.engine import execute,prepare,run
from simlab.export import export_dataset
from simlab.learning import examples,train
from simlab.server import build_server

class SandboxTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.cfg=defaults();self.cfg.update(sessions=90,decision_every=5,trading_enabled=True)
        self.data=generate("trend",42,90)
    def tearDown(self):self.temp.cleanup()
    def proposal(self,weights=None):
        return {"targets":[{"symbol":s,"weight":(weights or {}).get(s,.2),"reason":"test","evidence_ids":[]} for s in self.data["symbols"]],"thesis":"test","counter_thesis":"test"}
    def test_deterministic_market(self):
        self.assertEqual(self.data,generate("trend",42,90))
        self.assertNotEqual(self.data["sha256"],generate("trend",43,90)["sha256"])
    def test_market_validation_missing_bar_duplicate_time_bad_ohlc(self):
        for mutation in (lambda d:d["bars"][3]["assets"].pop("ALFA"),
                         lambda d:d["bars"][3].update(open_timestamp=d["bars"][2]["timestamp"]),
                         lambda d:d["bars"][3]["assets"]["ALFA"].update(high=1)):
            d=copy.deepcopy(self.data);mutation(d)
            with self.assertRaises(Invalid):validate_dataset(d)
    def test_observation_does_not_contain_future(self):
        obs=observation(self.data,40,None,self.cfg)
        altered=copy.deepcopy(self.data)
        for b in altered["bars"][41:]:
            for a in b["assets"].values():a["close"]*=10
        self.assertEqual(obs,observation(altered,40,None,self.cfg))
        self.assertNotIn("seed",obs);self.assertNotIn("scenario",obs)
        self.assertEqual(len(obs["history"]),21)
    def test_delayed_news_uses_availability(self):
        event={"id":"late","symbols":["ALFA"],"published_at":self.data["bars"][30]["timestamp"],
               "available_at":self.data["bars"][42]["timestamp"],"text":"Delayed report"}
        self.data["news"].append(event)
        self.assertNotIn("late",{e["id"] for e in observation(self.data,40,None,self.cfg)["news"]})
        self.assertIn("late",{e["id"] for e in observation(self.data,42,None,self.cfg)["news"]})
    def test_next_bar_execution_and_costs(self):
        broker=Broker(self.cfg,self.data["symbols"]);bar=self.data["bars"][30]
        broker.plan(self.proposal(),bar,set())
        self.assertEqual(len(broker.fills),0)
        with self.assertRaises(Invalid):broker.fill(bar)
        broker.fill(self.data["bars"][31])
        self.assertGreater(len(broker.fills),0)
        for f in broker.fills:
            self.assertGreater(f["price"],f["reference_open"]);self.assertGreater(f["fee"],0)
            self.assertEqual(f["filled_at"],self.data["bars"][31]["open_timestamp"])
    def test_invalid_targets_are_rejected(self):
        broker=Broker(self.cfg,self.data["symbols"])
        for proposal in [self.proposal({"ALFA":-.1}),self.proposal({"ALFA":.5}),self.proposal(dict.fromkeys(self.data["symbols"],.25))]:
            with self.assertRaises(Invalid):broker.plan(proposal,self.data["bars"][30],set())
        proposal=self.proposal();proposal["targets"][0]["evidence_ids"]=["imaginary"]
        with self.assertRaises(Invalid):broker.plan(proposal,self.data["bars"][30],set())
        proposal=self.proposal();proposal["targets"][0]["symbol"]="UNKNOWN"
        with self.assertRaises(Invalid):broker.plan(proposal,self.data["bars"][30],set())
    def test_gap_and_fees_never_overdraw_cash(self):
        cfg=dict(self.cfg,max_position=1,max_gross=1,min_fee=10,fee_bps=1000,slippage_bps=1000)
        broker=Broker(cfg,self.data["symbols"])
        broker.plan(self.proposal({"ALFA":1,"BETA":0,"GAMMA":0}),self.data["bars"][30],set())
        future=copy.deepcopy(self.data["bars"][31]);future["assets"]["ALFA"]["open"]*=5
        broker.fill(future)
        self.assertGreaterEqual(broker.cash,0)
        self.assertLess(broker.fills[0]["qty"],broker.orders[0]["qty"])
    def test_partial_fills_expire(self):
        broker=Broker(self.cfg,self.data["symbols"]);broker.plan(self.proposal(),self.data["bars"][30],set())
        bar=copy.deepcopy(self.data["bars"][31])
        for asset in bar["assets"].values():asset["volume"]=100
        broker.fill(bar)
        self.assertTrue(all(f["qty"]==1 for f in broker.fills))
        self.assertTrue(all(o["status"]=="partially_filled_expired" for o in broker.orders))
        self.assertFalse(broker.pending)
    def test_stop_retries_liquidation_after_partial_exit(self):
        broker=Broker(self.cfg,self.data["symbols"]);broker.plan(self.proposal(),self.data["bars"][30],set());broker.fill(self.data["bars"][31])
        crash=copy.deepcopy(self.data["bars"][32])
        for asset in crash["assets"].values():asset["close"]*=.5
        self.assertTrue(broker.protective_exit(crash));self.assertTrue(broker.stopped)
        low=copy.deepcopy(self.data["bars"][33])
        for asset in low["assets"].values():asset["volume"]=100
        broker.fill(low)
        self.assertTrue(any(p["qty"] for p in broker.positions.values()))
        broker.protective_exit(low);self.assertTrue(broker.pending)
        self.assertTrue(all(p["side"]=="sell" for p in broker.pending))
    def test_research_only_does_not_load_or_execute_trading(self):
        cfg=dict(self.cfg,trading_enabled=False)
        with patch("simlab.addons.trading.TradingAddon",side_effect=AssertionError("Must not instantiate")):
            _,result=run(cfg,self.root)
        self.assertEqual(result["status"],"completed");self.assertFalse(result["fills"])
        self.assertIsNone(result["metrics"]["return_pct"])
        self.assertTrue(all(d["proposal"] is None for d in result["decisions"]))
    def test_run_reproducibility(self):
        _,a=run(self.cfg,self.root);_,b=run(self.cfg,self.root)
        self.assertEqual(a["metrics"],b["metrics"]);self.assertEqual(a["fills"],b["fills"])
    def test_cash_control_and_benchmark(self):
        self.cfg["agents"]["trader"]["strategy"]="cash"
        _,result=run(self.cfg,self.root)
        self.assertEqual(result["metrics"]["return_pct"],0)
        self.assertGreater(len(result["benchmark_fills"]),0)
        self.assertGreater(result["benchmark_fills"][0]["fee"],0)
        self.assertEqual(result["benchmark_fills"][0]["filled_at"],self.data["bars"][73]["open_timestamp"])
    def test_exchange_pause_resume_and_idempotence(self):
        self.cfg["decision_every"]=100;self.cfg["agents"]["trader"]["provider"]="exchange"
        folder,result=run(self.cfg,self.root)
        self.assertEqual(result["status"],"awaiting_agent")
        request=read(folder/result["pending_request"])
        self.assertNotIn("market",request);self.assertNotIn("seed",request["input"]["observation"])
        response=rules("trader",request["input"],{"strategy":"buy_hold"})
        write(folder/"agent_io"/request["response_file"],response)
        result=execute(folder);again=execute(folder)
        self.assertEqual(result["status"],"completed")
        self.assertEqual(result,again)
        self.assertLessEqual(len(result["fills"]),3)
    def test_changed_run_cannot_resume(self):
        folder=prepare(self.cfg,self.root);cfg=read(folder/"config.json");cfg["cash"]+=1;write(folder/"config.json",cfg)
        with self.assertRaises(Invalid):execute(folder)
    def test_malformed_model_skips_execution_no_fallback(self):
        self.cfg["agents"]["trader"].update(provider="openai",model="test-model")
        with patch("simlab.agents.request_json",return_value={"status":"incomplete"}) as request:
            _,result=run(self.cfg,self.root)
        self.assertTrue(request.called);self.assertGreater(result["metrics"]["errors"],0)
        self.assertFalse(result["fills"])
    def test_refusal_and_unknown_research_evidence_rejected(self):
        cfg=copy.deepcopy(self.cfg);cfg["agents"]["research"].update(provider="openai",model="test-model")
        agents=Agents(cfg,self.root,{k:"test" for k in cfg["agents"]})
        payload={"observation":observation(self.data,30,None,self.cfg)}
        with patch("simlab.agents.request_json",return_value={"status":"completed","output":[{"type":"message","content":[{"type":"refusal"}]}]}):
            with self.assertRaises(Invalid):agents.call("research",payload)
        cfg["agents"]["research"]["provider"]="exchange"
        with self.assertRaises(Pending) as pending:agents.call("research",payload)
        req=read(pending.exception.path)
        write(self.root/"agent_io"/req["response_file"],{"findings":[{"symbol":"ALFA","summary":"claim","evidence_ids":["fake"]}],"uncertainty":"none"})
        with self.assertRaises(Invalid):agents.call("research",payload)
    def test_call_budget_caps_requests(self):
        self.cfg.update(max_model_calls=1);self.cfg["agents"]["trader"].update(provider="openai",model="test-model")
        with patch("simlab.agents.request_json",return_value={"status":"incomplete"}) as network:
            _,result=run(self.cfg,self.root)
        self.assertEqual(network.call_count,1);self.assertGreater(result["metrics"]["errors"],1)
    def test_strict_schema(self):
        for weight in ["0.2",float("nan"),True]:
            proposal=self.proposal();proposal["targets"][0]["weight"]=weight
            with self.assertRaises(Invalid):validate(proposal,SCHEMAS["trader"])
        proposal=self.proposal();proposal["endpoint"]="somewhere"
        with self.assertRaises(Invalid):validate(proposal,SCHEMAS["trader"])
    def test_partitioned_labels_do_not_cross_boundaries(self):
        for split,(start,end) in partitions(self.data).items():
            rows=list(examples(self.data,split,5))
            self.assertTrue(all(r["as_of"]>=self.data["bars"][start]["timestamp"] for r in rows))
            self.assertTrue(all(r["label_end"]<=self.data["bars"][end-1]["timestamp"] for r in rows))
    def test_training_is_unchanged_by_test_outcomes(self):
        data=generate("choppy",42,150);changed=copy.deepcopy(data)
        for bar in changed["bars"][120:]:
            for asset in bar["assets"].values():
                for key in ("open","high","low","close"):asset[key]*=3
        validate_dataset(changed)
        a=train(data,self.root/"a.json",epochs=20);b=train(changed,self.root/"b.json",epochs=20)
        for key in ("weights","bias","means","scales","train_metrics","validation_metrics","fit_through"):
            self.assertEqual(a[key],b[key])
        self.assertNotEqual(a["dataset_sha256"],b["dataset_sha256"])
    def test_trained_policy_only_runs_after_training(self):
        data=generate("trend",42,150);write(self.root/"market.json",data);train(data,self.root/"model.json",epochs=20)
        cfg=copy.deepcopy(self.cfg);cfg.update(dataset=str(self.root/"market.json"),trained_model=str(self.root/"model.json"))
        cfg["agents"]["trader"]["strategy"]="trained"
        _,result=run(cfg,self.root/"runs");self.assertEqual(result["metrics"]["errors"],0)
        cfg["split"]="train"
        with self.assertRaises(Invalid):prepare(cfg,self.root/"runs")
    def test_csv_import_and_duplicate_detection(self):
        path=self.root/"fixture.csv"
        with path.open("w",newline="") as handle:
            writer=csv.DictWriter(handle,fieldnames=["timestamp","open_timestamp","symbol","open","high","low","close","volume"]);writer.writeheader()
            for bar in self.data["bars"]:
                for symbol,asset in bar["assets"].items():writer.writerow(dict(timestamp=bar["timestamp"],open_timestamp=bar["open_timestamp"],symbol=symbol,**asset))
        imported=import_csv(path,source="SYNTHETIC import fixture; not real market data")
        self.assertEqual(imported["bars"],self.data["bars"])
        with path.open("a") as handle:handle.write(path.read_text().splitlines()[1]+"\n")
        with self.assertRaises(Invalid):import_csv(path,source="fixture")
    def test_export_preserves_asof_and_separate_labels(self):
        write(self.root/"data.json",self.data);manifest=export_dataset(self.root/"data.json",self.root/"exports")
        row=json.loads((self.root/"exports"/"train.jsonl").read_text().splitlines()[0])
        self.assertNotIn("label",row["input"]);self.assertGreater(row["label"]["label_end"],row["input"]["as_of"])
        self.assertGreater(manifest["counts"]["test"],0)
    def test_config_rejects_unsafe_or_malformed_values(self):
        for key,value in [("cash",-1),("trading_enabled","yes"),("decision_every",0),("fee_bps",float("nan")),("endpoint","https://broker.example")]:
            cfg=copy.deepcopy(self.cfg);cfg[key]=value
            with self.assertRaises(Invalid):validate_config(cfg)

class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=build_server(0);cls.port=cls.server.server_port
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def request(self,path,method="GET",body=None,headers=None):
        conn=http.client.HTTPConnection("127.0.0.1",self.port);conn.request(method,path,body=body,headers=headers or {})
        r=conn.getresponse();value=r.read();status=r.status;conn.close();return status,value
    def test_dashboard_assets_and_no_secrets(self):
        for path in ["/","/app.js","/styles.css","/api/runs"]:
            self.assertEqual(self.request(path)[0],200)
        status,body=self.request("/api/config");self.assertEqual(status,200)
        self.assertNotIn(b"OPENAI_API_KEY",body)
    def test_csrf_and_host_checks(self):
        self.assertEqual(self.request("/api/run","POST","{}",{"Content-Type":"application/json"})[0],403)
        self.assertEqual(self.request("/api/config",headers={"Host":"evil.example"})[0],403)
        token=json.loads(self.request("/api/config")[1])["token"]
        self.assertEqual(self.request("/api/run","POST","{}",{"X-Sandbox-Token":token,"Origin":"https://evil.example"})[0],403)
    def test_paths_cannot_escape(self):
        for path in ["/../config.json","/api/run/../../config.json","/.env"]:
            self.assertEqual(self.request(path)[0],404)

if __name__=="__main__":unittest.main()
