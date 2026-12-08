"""Offline labels are separate from all as-of model inputs."""
import json
from pathlib import Path
from .common import Invalid,read,write
from .data import validate_dataset
from .learning import examples

def export_dataset(path,output,horizon=5):
    data=validate_dataset(read(path)); output=Path(output);output.mkdir(parents=True,exist_ok=True)
    if type(horizon) is not int or not 1<=horizon<=20:raise Invalid("Horizon must be 1 to 20 bars")
    counts={}
    for split in ("train","validation","test"):
        rows=list(examples(data,split,horizon))
        with (output/(split+".jsonl")).open("w",encoding="utf-8") as handle:
            for row in rows:
                item={"input":{"as_of":row["as_of"],"symbol":row["symbol"],"features":row["x"]},
                    "label":{"positive_return":bool(row["y"]),"forward_return":row["forward_return"],"label_end":row["label_end"]}}
                handle.write(json.dumps(item,allow_nan=False)+"\n")
        counts[split]=len(rows)
    manifest={"dataset_sha256":data["sha256"],"data_kind":data["kind"],"source":data["source"],"horizon":horizon,
        "counts":counts,"purpose":"Backend-neutral supervised forecasting examples, not investment advice or optimal-trade labels.",
        "boundaries":"Features are as-of; outcomes are purged at each partition boundary. Fit on train only; use validation for selection; keep test held out.",
        "llm_note":"These are candidate data for a separate training workflow. No API model is fine-tuned, and no provider-specific format or access is assumed."}
    write(output/"manifest.json",manifest)
    return manifest

def export_decisions(folder,output):
    result=read(Path(folder)/"result.json")
    if result["status"]!="completed":raise Invalid("Complete the run before exporting decisions")
    rows=[{"as_of":d["as_of"],"input":{"observation":d["observation"],"research":d["research"]},
           "agent_output":d["proposal"],"risk_result":d["risk"],"error":d["error"],
           "split":result["config"]["split"],"data_kind":result["manifest"]["data_kind"],
           "quality":"Unreviewed agent decision; not a gold training label"} for d in result["decisions"]]
    Path(output).parent.mkdir(parents=True,exist_ok=True)
    Path(output).write_text("".join(json.dumps(r,allow_nan=False)+"\n" for r in rows),encoding="utf-8")
    return {"decisions":len(rows),"path":str(output)}
