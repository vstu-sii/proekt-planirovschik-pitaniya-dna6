import json
from pathlib import Path
from ml.experiments.lab5_offline_final_eval import run

def test_offline_eval_audits_historical_rows_and_backend_contract():
    report = run("tests/v1.json", "results/lab4_ab.json", "results/safety_review_variants.csv")
    assert report["unique_cases"] == 44
    assert report["logical_ab_rows"] == 88
    assert report["successes"] == 80
    assert report["backend_contract_audit"]["successful_ai_outputs_checked"] == 80
    assert report["backend_contract_audit"]["compatible_outputs"] == 0
    assert report["backend_contract_audit"]["incompatible_outputs"] == 80

def test_offline_eval_does_not_promote_pending_golden_references():
    report = run("tests/v1.json", "results/lab4_ab.json", "results/safety_review_variants.csv")
    assert report["golden_dataset_reference_status"]["approved_cases"] == 0
    assert report["golden_dataset_reference_status"]["pending_or_unapproved_cases"] == 44

def test_offline_eval_marks_human_review_not_audit_valid_without_reviewer():
    report = run("tests/v1.json", "results/lab4_ab.json", "results/safety_review_variants.csv")
    assert report["human_review"]["safety_critical_rows"]["pass"]["audit_valid_rows"] == 0
