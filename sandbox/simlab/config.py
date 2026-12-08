from copy import deepcopy
from pathlib import Path
from .common import Invalid, number, read
from .data import SCENARIOS

ROOT=Path(__file__).resolve().parent.parent

def defaults():
    return read(ROOT/"config.json")

def validate_config(value):
    cfg=deepcopy(value)
    if set(cfg)-set(defaults()):
        raise Invalid("Unknown configuration fields: "+", ".join(sorted(set(cfg)-set(defaults()))))
    for key,default in defaults().items():cfg.setdefault(key,default)
    if not isinstance(cfg["trading_enabled"],bool):raise Invalid("trading_enabled must be true or false")
    if not isinstance(cfg["label"],str) or len(cfg["label"])>100:raise Invalid("Invalid run label")
    if cfg["scenario"] not in SCENARIOS or cfg["split"] not in {"train","validation","test","all"}:
        raise Invalid("Unknown scenario or split")
    limits={"cash":(100,100000000),"max_position":(.01,1),"max_gross":(.01,1),
        "drawdown_stop":(.001,1),"slippage_bps":(0,1000),"fee_bps":(0,1000),
        "min_fee":(0,10),"max_participation":(.000001,1)}
    for key,(lo,hi) in limits.items():
        cfg[key]=number(cfg[key])
        if not lo<=cfg[key]<=hi:raise Invalid(f"{key} must be between {lo} and {hi}")
    for key,lo,hi in [("sessions",60,2000),("seed",0,2**31-1),("decision_every",1,100),
                      ("lookback",20,60),("max_model_calls",0,1000),("max_output_tokens",256,16000)]:
        if type(cfg[key]) is not int or not lo<=cfg[key]<=hi:raise Invalid(f"Invalid {key}")
    if not isinstance(cfg["agents"],dict) or set(cfg["agents"])!={"research","trader","reviewer"}:
        raise Invalid("Configure research, trader and reviewer roles")
    for role,spec in cfg["agents"].items():
        if not isinstance(spec,dict) or set(spec)!={"provider","model","strategy"}:
            raise Invalid("Agent settings need provider, model and strategy")
        if spec["provider"] not in {"rules","openai","ollama","exchange"}:raise Invalid("Unknown agent provider")
        if not isinstance(spec["model"],str) or len(spec["model"])>150:raise Invalid("Invalid model ID")
        if spec["provider"] in {"openai","ollama"} and not spec["model"].strip():raise Invalid("A model ID is required")
        if spec["strategy"] not in {"momentum","mean_reversion","cash","buy_hold","trained"}:raise Invalid("Unknown strategy")
    for key in ("dataset","trained_model"):
        if cfg[key] is not None and not isinstance(cfg[key],str):raise Invalid(f"Invalid {key} path")
    return cfg
