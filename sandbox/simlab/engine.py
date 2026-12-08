from __future__ import annotations
import hashlib
import uuid
from datetime import datetime,timezone
from pathlib import Path
from . import __version__
from .agents import Agents,evidence_ids
from .common import Invalid,Pending,fingerprint,number,read,stamp,write
from .config import ROOT,validate_config
from .data import generate,observation,partitions,validate_dataset

def code_hash():
    return fingerprint({str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in sorted((ROOT/"simlab").rglob("*.py"))})

def check_model(model,data,start):
    if model.get("type")!="logistic_direction_v1" or model.get("dataset_sha256")!=data["sha256"]:
        raise Invalid("The trained model must match this dataset and feature format")
    expected=fingerprint({k:v for k,v in model.items() if k!="model_sha256"})
    if expected!=model.get("model_sha256"):raise Invalid("Trained-model checksum mismatch")
    for key in ("weights","means","scales"):
        if len(model.get(key,[]))!=4:raise Invalid("Wrong trained-model dimensions")
        for value in model[key]:number(value)
    number(model["bias"])
    if any(s<=0 for s in model["scales"]):raise Invalid("Invalid model normalization")
    if stamp(model["fit_through"])>=stamp(data["bars"][start]["timestamp"]):
        raise Invalid("Evaluation overlaps training outcomes; use validation or test")

def prepare(cfg,runs=None):
    cfg=validate_config(cfg)
    data=validate_dataset(read(cfg["dataset"])) if cfg["dataset"] else generate(cfg["scenario"],cfg["seed"],cfg["sessions"])
    start,_=partitions(data)[cfg["split"]]
    trained=None
    if cfg["trading_enabled"] and cfg["agents"]["trader"]["strategy"]=="trained":
        if cfg["agents"]["trader"]["provider"]!="rules":raise Invalid("The trained statistical policy uses the rules provider")
        if not cfg["trained_model"]:raise Invalid("Choose a trained model artifact")
        trained=read(cfg["trained_model"])
        check_model(trained,data,start)
    now=datetime.now(timezone.utc)
    run_id=now.strftime("%Y%m%dT%H%M%S")+"-"+uuid.uuid4().hex[:8]
    folder=Path(runs or ROOT/"runs")/run_id
    folder.mkdir(parents=True,exist_ok=False)
    prompts={role:(ROOT/"prompts"/(role+".txt")).read_text(encoding="utf-8") for role in cfg["agents"]}
    manifest={"run_id":run_id,"created_at":now.isoformat(),"version":__version__,"code_sha256":code_hash(),
        "config_sha256":fingerprint(cfg),"dataset_sha256":data["sha256"],"prompts_sha256":fingerprint(prompts),
        "trained_model_sha256":fingerprint(trained),"data_kind":data["kind"],"source":data["source"]}
    for name,value in [("config",cfg),("market",data),("prompts",prompts),("trained_model",trained),("manifest",manifest)]:
        write(folder/(name+".json"),value)
    write(folder/"status.json",{"state":"ready","run_id":run_id})
    return folder

def execute(folder):
    folder=Path(folder)
    cfg=validate_config(read(folder/"config.json"))
    manifest=read(folder/"manifest.json")
    data=validate_dataset(read(folder/"market.json"))
    prompts=read(folder/"prompts.json")
    trained=read(folder/"trained_model.json")
    actual={"code_sha256":code_hash(),"config_sha256":fingerprint(cfg),"dataset_sha256":data["sha256"],
            "prompts_sha256":fingerprint(prompts),"trained_model_sha256":fingerprint(trained)}
    if any(manifest[k]!=value for k,value in actual.items()):
        raise Invalid("Run inputs or code changed. Create a new run instead of resuming this one.")
    if read(folder/"status.json").get("state")=="completed":return read(folder/"result.json")
    start,end=partitions(data)[cfg["split"]]
    if trained:check_model(trained,data,start)
    agents=Agents(cfg,folder,prompts,trained)
    addon=None
    if cfg["trading_enabled"]:
        from .addons.trading import TradingAddon
        addon=TradingAddon(cfg,data["symbols"])
    decisions=[]; daily=[]; errors=[]; review=None
    result={"manifest":manifest,"config":cfg,"metrics":{},"decisions":decisions,"daily":daily,
            "errors":errors,"curve":addon.curve if addon else [],"fills":[],"orders":[],"review":None}
    i=start

    def checkpoint(state,pending=None):
        if addon:
            result.update(fills=addon.broker.fills,orders=addon.broker.orders,alerts=addon.alerts,
                          benchmark_fills=addon.benchmark.fills)
        result["model_calls"]=agents.calls
        result["status"]=state
        result["pending_request"]=str(Path(pending).relative_to(folder)) if pending else None
        write(folder/"result.json",result)
        write(folder/"status.json",{"state":state,"run_id":manifest["run_id"],"completed_bars":len(daily),
            "total_bars":end-start,"as_of":data["bars"][i]["timestamp"],"pending_request":result["pending_request"]})

    try:
        checkpoint("running")
        for i in range(start,end):
            bar=data["bars"][i]
            portfolio=addon.tick(bar,first=i==start) if addon else None
            daily.append({"as_of":bar["timestamp"],"portfolio":portfolio,"supervisor":"checked",
                          "fills_to_date":len(addon.broker.fills) if addon else 0})
            if (i-start)%cfg["decision_every"]==0 and i<end-1:
                obs=observation(data,i,portfolio,cfg)
                record={"as_of":obs["as_of"],"observation":obs,"research":None,"proposal":None,"risk":None,"error":None}
                try:
                    record["research"]=agents.call("research",{"observation":obs})
                    if addon:
                        proposal=agents.call("trader",{"observation":obs,"research":record["research"]})
                        record["proposal"]=proposal
                        record["risk"]=addon.propose(proposal,bar,evidence_ids(obs))
                except Invalid as error:
                    record["error"]=str(error)
                    errors.append({"as_of":obs["as_of"],"message":str(error)})
                decisions.append(record)
                checkpoint("running")
        metrics={"return_pct":None,"benchmark_return_pct":None,"max_drawdown_pct":None,
                 "ending_equity":None,"fills":0,"fees":0}
        if addon:metrics.update(addon.finish(data["bars"][end-1]))
        metrics.update(decisions=len(decisions),errors=len(errors),bars=end-start,
            successful_research=sum(d["research"] is not None for d in decisions),
            accepted_proposals=sum(d["risk"] is not None for d in decisions),
            data_kind=data["kind"],source=data["source"],split=cfg["split"],trading_enabled=bool(addon),
            start=data["bars"][start]["timestamp"],end=data["bars"][end-1]["timestamp"])
        result["metrics"]=metrics
        try:
            review=agents.call("reviewer",{"metrics":metrics,"errors":errors,
                "daily":daily[-20:],"research_summary":[{"as_of":d["as_of"],"research":d["research"]} for d in decisions[-5:]]})
        except Invalid as error:
            errors.append({"as_of":metrics["end"],"message":"Reviewer: "+str(error)})
            metrics["errors"]=len(errors)
        result["review"]=review
        checkpoint("completed")
        from .report import save_report
        save_report(folder,result)
    except Pending as pending:
        checkpoint("awaiting_agent",pending.path)
    except Exception:
        checkpoint("failed")
        raise
    return result

def run(cfg,runs=None):
    folder=prepare(cfg,runs)
    return folder,execute(folder)
