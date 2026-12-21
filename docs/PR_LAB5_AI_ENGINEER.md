# Lab5: AI Engineer — Testing Deliverables

## What changed
- Finalized semester metrics report with API success, JSON contract, latency percentiles, token usage and observed Freemium charge.
- Added deterministic component ablation for cache, guard and strict JSON contract.
- Added offline replay audit over 44 Golden Dataset cases × 2 variants (88 logical rows).
- Added Delivery PR #13 response-contract validator and regression tests; identified 0/80 compatible historical successful outputs.
- Added executed final offline evaluation notebook, row-level JSON/CSV evidence and 88-row manual review workbook.
- Added AI handover documentation, explicit integration blockers and release-eval runbook.

## Validation
- `python -m pytest -q tests`: **33 passed, 0 failed**.
- `python -m ml.experiments.lab5_ablation --requests 100`: cache 100 -> 1 backend calls for 100 identical requests.
- `python -m ml.experiments.lab5_offline_final_eval ...`: 80/88 historical A/B successes; 0/80 backend-contract-compatible successful payloads.

## Important status
This PR does not claim release-tag live evaluation. Upstream main is `aab14ad...`; PR #13/#14/#15 are not integrated; no release tag or provider credentials are available. AI A/B output `{answer, assumptions, warnings}` does not match Delivery `MealPlanResponse`. Human reference dataset approval and safety reviewer identity are still missing. Release gate remains BLOCKED / NOT RUN.
