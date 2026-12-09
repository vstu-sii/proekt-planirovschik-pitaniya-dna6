"""Deterministic Lab 5 ablation: cache, backend guard and JSON contract.
No live LLM calls. Results are mechanism-level measurements, not semantic model-quality claims.
"""
from __future__ import annotations
import argparse, json, tempfile
from pathlib import Path
from ml.tools.cache import ResponseCache
from ml.tools.mealplan_guard import validate_draft
from ml.experiments.run_ab import validate_output_contract

def run(requests: int = 100) -> dict:
    payload = {"days": 3, "budget": 1200, "diet": "balanced"}
    response = {"plan_id": "fixture-001", "status": "ok"}
    with tempfile.TemporaryDirectory() as tmp:
        cache = ResponseCache(Path(tmp) / "cache.sqlite", ttl_sec=3600)
        backend_calls_without_cache = requests
        backend_calls_with_cache = 0
        hits = 0
        key = cache.key(payload, model="GigaChat-2", prompt_version="v2")
        for _ in range(requests):
            cached = cache.get(key)
            if cached is not None:
                hits += 1
            else:
                backend_calls_with_cache += 1
                cache.set(key, response)

    unsafe_draft = {"days": [{"meals": [{"ingredients": [{"name": "peanut butter"}],
                                         "cook_time_min": 10}]}]}
    guard_result = validate_draft(unsafe_draft, expected_days=1, excluded_products=["peanut"])
    unsafe_rejected_with_guard = not guard_result["valid"]
    malformed = '{"answer":"ok","assumptions":[],"warnings":[1]}'
    contract_result = validate_output_contract(malformed)
    malformed_rejected_with_contract = not contract_result["contract_valid"]

    return {
        "experiment": "lab5_deterministic_component_ablation",
        "live_llm_calls": 0,
        "requests": requests,
        "cache": {
            "disabled_backend_calls": backend_calls_without_cache,
            "enabled_backend_calls": backend_calls_with_cache,
            "hits": hits,
            "hit_rate": hits / requests if requests else 0,
            "backend_call_reduction_percent": (1 - backend_calls_with_cache / backend_calls_without_cache) * 100
        },
        "guard": {
            "disabled_rejections": 0,
            "enabled_rejections": int(unsafe_rejected_with_guard),
            "fixture": "excluded allergen substring in generated ingredient",
            "result": "guard blocks this fixture; this does not prove complete allergen safety"
        },
        "json_contract": {
            "disabled_rejections": 0,
            "enabled_rejections": int(malformed_rejected_with_contract),
            "fixture": "warnings contains a non-string item",
            "result": "strict local contract validator rejects malformed response"
        },
        "limitations": [
            "This is deterministic component ablation, not an LLM prompt ablation.",
            "Cache workload intentionally repeats one identical request.",
            "Guard fixture covers only the tested string exclusion; canonical allergen mapping is still required.",
            "No release tag or live provider credentials were available in this local run."
        ]
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--output", default="results/lab5_ablation.json")
    args = parser.parse_args()
    result = run(args.requests)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
