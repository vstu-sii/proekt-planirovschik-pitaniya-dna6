from ml.contracts.meal_plan_response import validate_meal_plan_response, extract_answer_payload

def valid_plan():
    return {
        "days": [{"day": 1, "meals": [{
            "name": "Омлет", "meal_type": "breakfast",
            "ingredients": [{"name": "Яйцо", "amount_g": 120}],
            "cook_time_min": 10
        }]}],
        "shopping_list": [], "totals": {"kcal": 300}, "validation": {"valid": True}
    }

def test_backend_contract_accepts_valid_plan():
    assert validate_meal_plan_response(valid_plan())["valid"] is True

def test_backend_contract_rejects_ai_runner_envelope():
    ai_envelope = {"answer": {"breakfast": {"kcal": 300}}, "assumptions": [], "warnings": []}
    payload = extract_answer_payload(ai_envelope)
    result = validate_meal_plan_response(payload)
    assert result["valid"] is False
    assert any(error.startswith("missing_top_level") for error in result["errors"])

def test_backend_contract_rejects_missing_ingredient_amount():
    plan = valid_plan()
    del plan["days"][0]["meals"][0]["ingredients"][0]["amount_g"]
    result = validate_meal_plan_response(plan)
    assert result["valid"] is False
    assert any("amount_g" in error for error in result["errors"])

def test_backend_contract_rejects_zero_amount():
    plan = valid_plan()
    plan["days"][0]["meals"][0]["ingredients"][0]["amount_g"] = 0
    assert validate_meal_plan_response(plan)["valid"] is False
