"""Reproducible personalities and simulation-only rank/team recommendations."""
import random
from decimal import Decimal as D

ARCHETYPES=("analytical","aggressive","conservative","contrarian","adaptive","experimental")
PROFILES=((95,50,40,85,65,45),(50,95,90,40,60,55),(90,30,15,80,40,20),
          (80,60,60,95,70,80),(75,85,50,65,95,75),(65,65,70,75,85,95))
ATTRIBUTES=("evidence","speed","risk_appetite","skepticism","adaptability","exploration")
RANKS=("Junior Trader","Trader","Senior Trader","Portfolio Manager","Hedge Fund Manager")

def personality(seed):
    rng=random.Random(str(seed))
    weights=[rng.randint(1,100) for _ in ARCHETYPES]
    total=sum(weights)
    return {"weights":dict(zip(ARCHETYPES,[round(w/total,6) for w in weights])),
            "attributes":{name:round(sum(w*p[i] for w,p in zip(weights,PROFILES))/total,2)
                          for i,name in enumerate(ATTRIBUTES)}}

def leaderboard(state):
    from dominion.departments.portfolio.service import equity
    rows=[]
    for name,a in state["accounts"].items():
        ret=equity(a,state["marks"])/D(a["initial"])-1
        dd=D(a["worst_drawdown"])
        closed=a["closed"]
        score=ret-2*dd
        qualified=closed>=20 and ret>0 and not a["halted"]
        # More rank tiers require larger samples and lower drawdown; no automatic capital changes.
        level=0
        if qualified:
            level=1
            if closed>=50 and dd<=D(".08") and score>0: level=2
            if closed>=100 and dd<=D(".05") and score>0: level=3
            if closed>=200 and dd<=D(".03") and score>0: level=4
        rows.append({"agent":name,"score":str(score),"return":str(ret),"drawdown":str(dd),
                     "closed":closed,"wins":a["wins"],"rank":RANKS[level],"rank_level":level,
                     "capital_multiplier_proposed":str(D(1)+D(level)/4),
                     "knowledge_tier_proposed":level,"halted":a["halted"],
                     "challenger_review":a["loss_streak"]>=5 and closed>=10,
                     "team_expansion_review":level>=2,"personality":personality(name)})
    return sorted(rows,key=lambda r:(-D(r["score"]),r["agent"]))

def hierarchy_trial(incumbent,challenger,incumbent_score,challenger_score,samples,approved=False):
    """Permanent subordinate relationship after an explicitly approved comparable trial."""
    if samples<30 or not approved:
        return {"status":"review_required","minimum_comparable_closed_positions":30}
    if D(str(incumbent_score))==D(str(challenger_score)):
        return {"status":"tie"}
    lead,sub=(challenger,incumbent) if D(str(challenger_score))>D(str(incumbent_score)) else (incumbent,challenger)
    return {"status":"proposed_hierarchy","lead":lead,"subordinate":sub,
            "subordinate_can_rechallenge":False}
