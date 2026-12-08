from __future__ import annotations
import argparse
import copy
import json
import sys
from pathlib import Path
from .common import Invalid,read,write
from .config import ROOT,defaults
from .data import SCENARIOS,generate,import_csv,validate_dataset
from .engine import execute,run
from .export import export_dataset,export_decisions
from .learning import train

def main(argv=None):
    parser=argparse.ArgumentParser(description="Agent sandbox: replay, research and training; optional simulated trading")
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("run",help="Run research, optionally with the trading add-on")
    p.add_argument("--config",default=str(ROOT/"config.json"));p.add_argument("--label")
    p.add_argument("--trading",action="store_true");p.add_argument("--scenario",choices=SCENARIOS)
    p.add_argument("--seed",type=int);p.add_argument("--sessions",type=int);p.add_argument("--decision-every",type=int)
    p.add_argument("--dataset");p.add_argument("--trained-model");p.add_argument("--split",choices=["train","validation","test","all"])
    p.add_argument("--strategy",choices=["momentum","mean_reversion","buy_hold","cash","trained"])
    p.add_argument("--trader-provider",choices=["rules","exchange","openai","ollama"]);p.add_argument("--model")
    p.add_argument("--runs",default=str(ROOT/"runs"))
    p=sub.add_parser("resume");p.add_argument("run_folder")
    p=sub.add_parser("generate");p.add_argument("--scenario",choices=SCENARIOS,default="trend")
    p.add_argument("--seed",type=int,default=42);p.add_argument("--sessions",type=int,default=240)
    p.add_argument("--output",required=True)
    p=sub.add_parser("import",help="Import synchronized historical OHLCV CSV and optional news JSONL")
    p.add_argument("--prices",required=True);p.add_argument("--news");p.add_argument("--source",required=True)
    p.add_argument("--price-basis",choices=["as_traded_no_actions","split_adjusted"],default="as_traded_no_actions")
    p.add_argument("--output",required=True)
    p=sub.add_parser("train",help="Fit the small local statistical model on the train partition")
    p.add_argument("--dataset",required=True);p.add_argument("--output",required=True);p.add_argument("--horizon",type=int,default=5)
    p=sub.add_parser("export",help="Export partitioned supervised examples; never calls a training API")
    p.add_argument("--dataset",required=True);p.add_argument("--output",required=True);p.add_argument("--horizon",type=int,default=5)
    p=sub.add_parser("export-decisions");p.add_argument("run_folder");p.add_argument("--output",required=True)
    p=sub.add_parser("compare",help="Compare frozen built-in policies across generated market regimes")
    p.add_argument("--seeds",default="7,42,91");p.add_argument("--scenarios",default=",".join(SCENARIOS))
    p.add_argument("--strategies",default="momentum,mean_reversion,buy_hold,cash")
    p.add_argument("--runs",default=str(ROOT/"runs"));p.add_argument("--output",default=str(ROOT/"experiments"/"comparison.json"))
    p=sub.add_parser("ui");p.add_argument("--port",type=int,default=8765);p.add_argument("--no-browser",action="store_true")
    args=parser.parse_args(argv)
    try:
        if args.command=="run":
            cfg=read(args.config)
            for key in ("label","scenario","seed","sessions","decision_every","dataset","trained_model","split"):
                value=getattr(args,key,None)
                if value is not None:cfg[key]=value
            if args.trading:cfg["trading_enabled"]=True
            for flag,key in [("strategy","strategy"),("trader_provider","provider"),("model","model")]:
                if getattr(args,flag) is not None:cfg["agents"]["trader"][key]=getattr(args,flag)
            folder,result=run(cfg,args.runs)
            output={"run_folder":str(folder),"status":result["status"],"metrics":result["metrics"],"pending_request":result.get("pending_request")}
        elif args.command=="resume":
            result=execute(args.run_folder)
            output={"run_folder":args.run_folder,"status":result["status"],"metrics":result["metrics"],"pending_request":result.get("pending_request")}
        elif args.command in {"generate","import"}:
            data=generate(args.scenario,args.seed,args.sessions) if args.command=="generate" else import_csv(args.prices,args.news,args.source,args.price_basis)
            write(args.output,data)
            output={"dataset":args.output,"kind":data["kind"],"bars":len(data["bars"]),"sha256":data["sha256"]}
        elif args.command=="train":output=train(validate_dataset(read(args.dataset)),args.output,args.horizon)
        elif args.command=="export":output=export_dataset(args.dataset,args.output,args.horizon)
        elif args.command=="export-decisions":output=export_decisions(args.run_folder,args.output)
        elif args.command=="compare":
            rows=[]
            for scenario in args.scenarios.split(","):
                for seed in map(int,args.seeds.split(",")):
                    for strategy in args.strategies.split(","):
                        cfg=defaults();cfg.update(trading_enabled=True,scenario=scenario,seed=seed,label=f"{scenario}-{seed}-{strategy}")
                        cfg["agents"]["trader"]["strategy"]=strategy
                        folder,result=run(cfg,args.runs)
                        rows.append({"run_id":folder.name,"scenario":scenario,"seed":seed,"strategy":strategy,
                                     "dataset_sha256":result["manifest"]["dataset_sha256"],"metrics":result["metrics"]})
            output={"provenance":"Synthetic software experiments; no real-market data or profitability claim", "split":"test", "runs":rows}
            write(args.output,output)
            output={"comparison":args.output,"completed_runs":len(rows)}
        else:
            from .server import serve
            serve(args.port,not args.no_browser);return 0
        print(json.dumps(output,indent=2,allow_nan=False));return 0
    except (Invalid,ValueError,KeyError,TypeError,OSError) as error:
        print("Sandbox error: "+str(error),file=sys.stderr);return 1

if __name__=="__main__":raise SystemExit(main())
