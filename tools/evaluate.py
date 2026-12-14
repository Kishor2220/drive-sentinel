"""Aggregate local consented, independently labeled trial outcomes from CSV."""
import argparse
import csv
from collections import defaultdict
import json
import math
from statistics import median

# (module, ground truth, positive output, metric)
RULES = (
    ("identity","genuine","matched","genuine_authentication_success"),
    ("identity","impostor","matched","false_acceptance"),
    ("identity","genuine","mismatch","false_rejection"),
    ("pad","attack","live","APCER"),
    ("pad","bona_fide","suspected_spoof","BPCER"),
    ("liveness","attempt","completed","liveness_completion"),
    ("substitution","changed","detected","substitution_detection"),
    ("intervention","present","alert","intervention_recall"),
)
OPTIONS = {"identity":{"matched","mismatch"}, "pad":{"live","suspected_spoof"},
           "liveness":{"completed","failed"}, "substitution":{"detected","missed"},
           "intervention":{"alert","clear"}}


def rate(n,d):
    if not d:
        return {"count":n,"denominator":0,"rate":None,"wilson95":None}
    p, z = n/d, 1.95996398454
    scale = 1+z*z/d
    center = (p+z*z/(2*d))/scale
    half = z*math.sqrt(p*(1-p)/d+z*z/(4*d*d))/scale
    return {"count":n,"denominator":d,"rate":p,"wilson95":[max(0.,center-half),min(1.,center+half)]}


def evaluate(rows):
    groups = defaultdict(list)
    seen = set()
    for row in rows:
        module, truth, result = (row[k] for k in ("module","truth","result"))
        trial = row["trial"].strip()
        if not trial or (trial,module) in seen or not row["condition"].strip():
            raise ValueError("Expected a unique trial/module pair and a condition")
        seen.add((trial,module))
        allowed_truth = {t for m,t,_,_ in RULES if m == module}
        if module == "intervention":
            allowed_truth.add("absent")
        if truth not in allowed_truth or result not in OPTIONS[module] | {"uncertain","unavailable"}:
            raise ValueError("Unknown module, ground truth or result")
        latency = float(row["latency_ms"]) if row.get("latency_ms") else None
        if latency is not None and (not math.isfinite(latency) or latency < 0):
            raise ValueError("Latency must be finite and non-negative")
        for group in (None,row["condition"]):
            groups[group].append((module,truth,result,latency))
    def summary(group):
        out = {"trials":len(group)}
        for module,truth,positive,name in RULES:
            values = [result for m,t,result,_ in group if m == module and t == truth]
            out[name] = rate(values.count(positive),len(values))
        alerts = [t for m,t,r,_ in group if m == "intervention" and r == "alert"]
        out["intervention_precision"] = rate(alerts.count("present"),len(alerts))
        out["by_module"] = {}
        for module in OPTIONS:
            values = [r for m,_,r,_ in group if m == module]
            latency = [v for m,_,_,v in group if m == module and v is not None]
            out["by_module"][module] = {r:rate(values.count(r),len(values)) for r in ("uncertain","unavailable")}
            out["by_module"][module].update(latency_count=len(latency),median_latency_ms=median(latency) if latency else None)
        return out
    return {"overall":summary(groups.pop(None, [])), "conditions":{k:summary(v) for k,v in groups.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path")
    args = parser.parse_args()
    with open(args.csv_path,newline="",encoding="utf-8-sig") as source:
        print(json.dumps(evaluate(csv.DictReader(source)),indent=2,allow_nan=False))
