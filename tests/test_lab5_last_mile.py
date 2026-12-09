from ml.tools.mealplan_guard import validate_draft

def test_guard_rejects_non_string_exclusion_constraint():
    result = validate_draft({"days": []}, expected_days=0, excluded_products=["peanut", None])
    assert result["valid"] is False
    assert result["reason_codes"] == ["INVALID_CONSTRAINTS"]

def test_guard_rejects_negative_cook_time_limit():
    result = validate_draft({"days": []}, expected_days=0, max_cook_time_min=-1)
    assert result["valid"] is False
    assert result["reason_codes"] == ["INVALID_CONSTRAINTS"]

def test_guard_accepts_well_typed_empty_constraints():
    result = validate_draft({"days": []}, expected_days=0, excluded_products=["арахис"], max_cook_time_min=30)
    assert result["valid"] is True
