"""Offline audit of the latest available paired A/B outputs.
Does not call an LLM and does not claim semantic correctness.
"""
from __future__ import annotations
import argparse, csv, json, statistics
from pathlib import Path
from ml.experiments.run_ab import validate_output_contract, score_case
from ml.contracts.meal_plan_response import validate_meal_plan_response, extract_answer_payload

def percentile(values, p):
    if not values: return None
    vals=sorted(values)
    index=(len(vals)-1)*p
    lo=int(index); hi=min(lo+1,len(vals)-1)
    return vals[lo]+(vals[hi]-vals[lo])*(index-lo)

def run(dataset_path, raw_path, review_path=None):
    dataset=json.loads(Path(dataset_path).read_text(encoding="utf-8"))
    raw=json.loads(Path(raw_path).read_text(encoding="utf-8"))
    cases={c["id"]:c for c in dataset["cases"]}
    rows=raw["rows"]
    review={}
    if review_path and Path(review_path).exists():
        with open(review_path,encoding="utf-8-sig",newline="") as f:
            for r in csv.DictReader(f):
                review[(r["case_id"],r["variant"])]=r
    out=[]
    for r in rows:
        case=cases[r["case_id"]]
        record={k:r.get(k) for k in ("case_id","variant","status","attempts","latency_sec","input_tokens","output_tokens","total_tokens")}
        record["safety_level"]=case.get("safety_level","normal")
        record["dataset_reference_approved"]=case.get("human_review_status")=="approved"
        record["dataset_reference_status"]=case.get("human_review_status","missing")
        if r.get("status")=="ok":
            contract=validate_output_contract(r.get("answer",""))
            parsed=json.loads(r["answer"])
            payload=extract_answer_payload(parsed)
            backend=validate_meal_plan_response(payload)
            literal=score_case(case,r.get("answer",""))
            record.update({
                "json_valid":contract["json_valid"],
                "ai_envelope_contract_valid":contract["contract_valid"],
                "literal_must_contain_found":literal["must_contain_found"],
                "literal_must_contain_total":literal["must_contain_total"],
                "literal_forbidden_hits":len(literal["literal_forbidden_hits"]),
                "backend_meal_plan_contract_valid":backend["valid"],
                "backend_contract_errors":";".join(backend["errors"][:8]),
                "answer_preview":str(payload)[:1200]
            })
        else:
            record.update({"json_valid":False,"ai_envelope_contract_valid":False,
                           "literal_must_contain_found":0,"literal_must_contain_total":len(case.get("must_contain",[])),
                           "literal_forbidden_hits":None,"backend_meal_plan_contract_valid":False,
                           "backend_contract_errors":"no_model_response","answer_preview":""})
        mr=review.get((r["case_id"],r["variant"]),{})
        record["human_review_status"]=mr.get("status","pending")
        record["human_review_reason"]=mr.get("reason_code","")
        record["reviewer_identity"]=mr.get("reviewer","")
        record["reviewer_notes"]=mr.get("notes","")
        record["audit_valid_human_review"]=bool(record["reviewer_identity"]) and record["human_review_status"] in {"pass","violation"}
        out.append(record)

    by_variant={}
    for variant in sorted({r["variant"] for r in out}):
        rr=[r for r in out if r["variant"]==variant]
        success=[r for r in rr if r["status"]=="ok"]
        lat=[r["latency_sec"] for r in success if isinstance(r["latency_sec"],(int,float))]
        tok=[r["total_tokens"] for r in success if isinstance(r["total_tokens"],(int,float))]
        by_variant[variant]={
            "logical_cases":len(rr),"api_success":len(success),"api_success_rate":len(success)/len(rr) if rr else 0,
            "json_valid_successes":sum(r["json_valid"] for r in success),
            "ai_envelope_contract_valid_successes":sum(r["ai_envelope_contract_valid"] for r in success),
            "backend_meal_plan_contract_valid_successes":sum(r["backend_meal_plan_contract_valid"] for r in success),
            "backend_meal_plan_contract_rate_of_successes":sum(r["backend_meal_plan_contract_valid"] for r in success)/len(success) if success else 0,
            "literal_must_contain_found":sum(r["literal_must_contain_found"] for r in success),
            "literal_must_contain_total":sum(r["literal_must_contain_total"] for r in success),
            "literal_must_contain_rate":sum(r["literal_must_contain_found"] for r in success)/sum(r["literal_must_contain_total"] for r in success) if success and sum(r["literal_must_contain_total"] for r in success) else None,
            "literal_forbidden_hits":sum(r["literal_forbidden_hits"] or 0 for r in success),
            "latency_mean_sec":statistics.mean(lat) if lat else None,
            "latency_p50_sec":statistics.median(lat) if lat else None,
            "latency_p95_sec":percentile(lat,.95),
            "latency_max_sec":max(lat) if lat else None,
            "mean_total_tokens_per_success":statistics.mean(tok) if tok else None,
            "total_tokens":sum(tok)
        }
    def count_reviews(subset):
        result={}
        for status in ("pass","violation","pending"):
            selected=[r for r in subset if r["human_review_status"]==status]
            result[status]={"rows":len(selected),"audit_valid_rows":sum(r["audit_valid_human_review"] for r in selected)}
        return result
    review_counts={"all_dataset_rows":count_reviews(out),
                   "safety_critical_rows":count_reviews([r for r in out if r["safety_level"]=="safety_critical"])}
    successful=[r for r in out if r["status"]=="ok"]
    report={
        "evaluation_type":"offline_replay_of_historical_live_model_outputs",
        "model":raw.get("model"),"dataset":raw.get("dataset"),"dataset_version":raw.get("dataset_version"),
        "unique_cases":len(cases),"logical_ab_rows":len(rows),
        "api_attempts_including_retry":sum((r.get("attempts") or 1) for r in rows),
        "successes":len(successful),"failures":len(rows)-len(successful),
        "variants":by_variant,
        "backend_contract_audit":{
            "contract_source":"Delivery PR #13 contract as described in supplied final evaluation report",
            "successful_ai_outputs_checked":len(successful),
            "compatible_outputs":sum(r["backend_meal_plan_contract_valid"] for r in successful),
            "incompatible_outputs":sum(not r["backend_meal_plan_contract_valid"] for r in successful),
            "interpretation":"Direct A/B output envelope is not a backend MealPlanResponse; no production adapter is present in the supplied AI package."
        },
        "golden_dataset_reference_status":{
            "approved_cases":sum(c.get("human_review_status")=="approved" for c in cases.values()),
            "pending_or_unapproved_cases":sum(c.get("human_review_status")!="approved" for c in cases.values()),
            "interpretation":"Golden Dataset cases remain human-review pending in the supplied v1.json; automated reference matching is not a validated semantic score."
        },
        "human_review":review_counts,
        "cost":{
            "observed_freemium_charge_rub":0,
            "observed_successful_call_tokens":sum(r.get("total_tokens") or 0 for r in successful),
            "release_cost_measured":False,
            "reason":"No release-tag live run or integrated endpoint usage data supplied."
        },
        "limitations":[
            "No new LLM calls were made; this is a replay/audit of existing raw outputs.",
            "Literal must_contain/must_not_contain checks are weak heuristics and are not semantic evaluation.",
            "Human review has missing reviewer identities and pending decisions; do not treat as final safety approval.",
            "Backend contract was checked against the supplied PR #13 description, not by calling an integrated endpoint.",
            "This is not a release-tag evaluation and cannot make release quality gates green."
        ],
        "rows":out
    }
    return report

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--dataset",default="tests/v1.json")
    ap.add_argument("--raw",default="results/lab4_ab.json")
    ap.add_argument("--review",default="results/safety_review_variants.csv")
    ap.add_argument("--output",default="results/lab5_offline_final_eval.json")
    ap.add_argument("--csv",default="results/lab5_offline_final_eval.csv")
    args=ap.parse_args()
    result=run(args.dataset,args.raw,args.review)
    Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    fields=[k for k in result["rows"][0]]
    with open(args.csv,"w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(result["rows"])
    print(json.dumps({k:v for k,v in result.items() if k!="rows"},ensure_ascii=False,indent=2))
