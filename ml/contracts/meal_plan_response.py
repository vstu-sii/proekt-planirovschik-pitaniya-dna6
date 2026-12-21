"""Offline validator for the backend MealPlanResponse contract described by Delivery PR #13.
This module is a contract test/adapter boundary, not a production endpoint integration.
"""
from __future__ import annotations
from typing import Any

TOP_LEVEL_REQUIRED = {"days", "shopping_list", "totals", "validation"}
DAY_REQUIRED = {"day", "meals"}
MEAL_REQUIRED = {"name", "meal_type", "ingredients", "cook_time_min"}
INGREDIENT_REQUIRED = {"name", "amount_g"}

def validate_meal_plan_response(value: Any) -> dict[str, Any]:
    errors: list[str] = []
    if not isinstance(value, dict):
        return {"valid": False, "errors": ["response_must_be_object"]}
    missing = TOP_LEVEL_REQUIRED - set(value)
    if missing:
        errors.append("missing_top_level:" + ",".join(sorted(missing)))
    if not isinstance(value.get("days"), list) or not value.get("days"):
        errors.append("days_must_be_nonempty_array")
        days = []
    else:
        days = value["days"]
    for di, day in enumerate(days):
        if not isinstance(day, dict):
            errors.append(f"days[{di}]_must_be_object")
            continue
        miss = DAY_REQUIRED - set(day)
        if miss:
            errors.append(f"days[{di}]_missing:" + ",".join(sorted(miss)))
        meals = day.get("meals")
        if not isinstance(meals, list) or not meals:
            errors.append(f"days[{di}].meals_must_be_nonempty_array")
            continue
        for mi, meal in enumerate(meals):
            path = f"days[{di}].meals[{mi}]"
            if not isinstance(meal, dict):
                errors.append(path + "_must_be_object")
                continue
            miss = MEAL_REQUIRED - set(meal)
            if miss:
                errors.append(path + "_missing:" + ",".join(sorted(miss)))
            ingredients = meal.get("ingredients")
            if not isinstance(ingredients, list) or not ingredients:
                errors.append(path + ".ingredients_must_be_nonempty_array")
                continue
            for ii, ingredient in enumerate(ingredients):
                ipath = path + f".ingredients[{ii}]"
                if not isinstance(ingredient, dict):
                    errors.append(ipath + "_must_be_object")
                    continue
                miss = INGREDIENT_REQUIRED - set(ingredient)
                if miss:
                    errors.append(ipath + "_missing:" + ",".join(sorted(miss)))
                amount = ingredient.get("amount_g")
                if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount <= 0:
                    errors.append(ipath + ".amount_g_must_be_positive_number")
            cook = meal.get("cook_time_min")
            if isinstance(cook, bool) or not isinstance(cook, (int, float)) or cook < 0:
                errors.append(path + ".cook_time_min_must_be_nonnegative_number")
            if not isinstance(meal.get("name"), str) or not meal.get("name","").strip():
                errors.append(path + ".name_must_be_nonempty_string")
            if not isinstance(meal.get("meal_type"), str) or not meal.get("meal_type","").strip():
                errors.append(path + ".meal_type_must_be_nonempty_string")
    for key in ("shopping_list", "totals", "validation"):
        if key in value and not isinstance(value[key], (list, dict)):
            errors.append(key + "_must_be_array_or_object")
    return {"valid": not errors, "errors": errors}

def extract_answer_payload(model_output: dict[str, Any]) -> Any:
    """Extract the payload from the AI runner envelope without inventing missing fields."""
    return model_output.get("answer") if isinstance(model_output, dict) else None
