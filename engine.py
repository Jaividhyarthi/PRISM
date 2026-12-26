"""Pure, testable accessibility screening and retrofit planning. Not certification."""
from math import isfinite
import heapq

RULE_VERSION = "PRISM-demo-1.0"
# Configurable screening thresholds, illustrative; verify governing standards for each site.
RULES = {
    "entrance": {"label":"Entrance clear width","unit":"mm","min":900,"cost":18000,"fix":"Widen clear opening","quantity":"1 doorway"},
    "ramp": {"label":"Ramp gradient","unit":"%","max":8.33,"cost":28500,"fix":"Regrade or extend ramp","quantity":"Site-dependent ramp"},
    "corridor": {"label":"Corridor clear width","unit":"mm","min":1200,"cost":4500,"fix":"Remove movable obstructions","quantity":"1 route section"},
    "toilet": {"label":"Turning clearance","unit":"mm","min":1500,"cost":32000,"fix":"Reconfigure accessible toilet","quantity":"1 compartment"},
    "threshold": {"label":"Threshold height","unit":"mm","max":12,"cost":3500,"fix":"Install flush transition","quantity":"1 transition"},
}
NODES = {"approach":(85,220),"entrance":(235,220),"lobby":(395,220),"corridor":(555,220),"toilet":(555,95),"service":(705,220),"ramp":(235,350)}
EDGES = [("approach","entrance","threshold",15),("approach","ramp","ramp",20),("ramp","entrance",None,8),("entrance","lobby","entrance",10),("lobby","corridor","corridor",18),("corridor","toilet","toilet",10),("corridor","service",None,12)]

def evaluate(measurements):
    out=[]
    for k,r in RULES.items():
        m=measurements.get(k,{})
        value=m.get("value")
        uncertainty=m.get("uncertainty",0)
        valid=isinstance(value,(float,int)) and not isinstance(value,bool) and isfinite(value) and value>=0 and isinstance(uncertainty,(float,int)) and not isinstance(uncertainty,bool) and isfinite(uncertainty) and uncertainty>=0
        status="unknown"
        limit=r.get("min",r.get("max"))
        if valid and m.get("verified") and m.get("evidence"):
            lo,hi=value-uncertainty,value+uncertainty
            if "min" in r: status="pass" if lo>=limit else "fail" if hi<limit else "unknown"
            else: status="pass" if hi<=limit else "fail" if lo>limit else "unknown"
        out.append({"key":k,**r,"value":value if valid else None,"uncertainty":uncertainty if valid else None,"limit":limit,"status":status,"evidence":m.get("evidence",""),"verified":bool(m.get("verified"))})
    return out

def route(findings, selected=(), destination="service"):
    status={f["key"]:f["status"] for f in findings}
    graph={k:[] for k in NODES}
    for a,b,rule,d in EDGES:
        if rule and rule not in selected and status.get(rule)!="pass":continue
        graph[a].append((b,d));graph[b].append((a,d))
    q=[(0,"approach",[])];seen=set()
    while q:
        dist,node,path=heapq.heappop(q)
        if node in seen:continue
        seen.add(node);path=path+[node]
        if node==destination:return {"reachable":True,"distance":dist,"path":path}
        for nxt,w in graph[node]:
            if nxt not in seen:heapq.heappush(q,(dist+w,nxt,path))
    return {"reachable":False,"distance":None,"path":[]}

def analysis(measurements):
    f=evaluate(measurements)
    counts={s:sum(x["status"]==s for x in f) for s in ("pass","fail","unknown")}
    opts=[{"key":x["key"],"title":x["fix"],"quantity":x["quantity"],"low":int(x["cost"]*.8),"high":int(x["cost"]*1.3),"status":x["status"]} for x in f if x["status"]=="fail"]
    return {"findings":f,"counts":counts,"coverage":round(100*(counts["pass"]+counts["fail"])/len(f)),"screening_score":round(100*counts["pass"]/len(f)),"options":opts,"route":route(f),"rule_version":RULE_VERSION}
