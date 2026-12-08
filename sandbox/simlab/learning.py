from __future__ import annotations
import math
import random
import statistics
from .common import Invalid, fingerprint, write
from .data import features, partitions

def sigmoid(x):
    return 1/(1+math.exp(-max(-30,min(30,x))))

def examples(data, split, horizon=5):
    start,end = partitions(data)[split]
    # Purge all examples whose forward outcome would cross the split boundary.
    for i in range(max(20,start),end-horizon):
        for symbol in data["symbols"]:
            value = data["bars"][i+horizon]["assets"][symbol]["close"]/data["bars"][i+1]["assets"][symbol]["open"]-1
            yield {"as_of":data["bars"][i]["timestamp"],"label_end":data["bars"][i+horizon]["timestamp"],
                "symbol":symbol,"x":features(data,i,symbol),"y":int(value>0),"forward_return":value}

def predict(model, x):
    z = [(a-b)/c for a,b,c in zip(x,model["means"],model["scales"])]
    return sigmoid(model["bias"]+sum(a*b for a,b in zip(z,model["weights"])))

def train(data, output, horizon=5, epochs=350):
    if not isinstance(horizon,int) or not 1<=horizon<=20:
        raise Invalid("Training horizon must be 1 to 20 bars")
    rows=list(examples(data,"train",horizon))
    if len(rows)<50 or len({r["y"] for r in rows})<2:
        raise Invalid("Training needs at least 50 examples and both outcome classes")
    means=[statistics.mean(r["x"][j] for r in rows) for j in range(4)]
    scales=[max(1e-6,statistics.pstdev(r["x"][j] for r in rows)) for j in range(4)]
    model={"type":"logistic_direction_v1","weights":[0.0]*4,"bias":0.0,"means":means,"scales":scales}
    for _ in range(epochs):
        gradient=[0.0]*4; bias_gradient=0.0
        for row in rows:
            z=[(a-b)/c for a,b,c in zip(row["x"],means,scales)]
            error=predict(model,row["x"])-row["y"]
            bias_gradient+=error
            for j in range(4):
                gradient[j]+=error*z[j]
        for j in range(4):
            model["weights"][j]-=.05*(gradient[j]/len(rows)+.02*model["weights"][j])
        model["bias"]-=.05*bias_gradient/len(rows)
    def score(split):
        sample=list(examples(data,split,horizon))
        if not sample:return {}
        p=[predict(model,r["x"]) for r in sample]
        return {"examples":len(sample),"accuracy":sum((v>=.5)==r["y"] for v,r in zip(p,sample))/len(sample),
                "positive_rate":statistics.mean(r["y"] for r in sample),
                "log_loss":-statistics.mean(r["y"]*math.log(max(1e-9,v))+(1-r["y"])*math.log(max(1e-9,1-v)) for v,r in zip(p,sample))}
    model.update({"dataset_sha256":data["sha256"],"data_kind":data["kind"],"horizon":horizon,
        "fit_through":max(r["label_end"] for r in rows),"feature_names":["return_5","return_20","volatility_20","distance_from_sma20"],
        "train_metrics":score("train"),"validation_metrics":score("validation"),
        "test_metrics":"Not inspected during fitting. Run a separate test replay.",
        "limitations":"A small statistical signal model, not LLM fine-tuning; classification accuracy is not trading profit."})
    model["model_sha256"]=fingerprint(model)
    write(output,model)
    return model
