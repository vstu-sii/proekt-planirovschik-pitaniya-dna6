"""Controlled Demo Day checks. Run with run_demo.py against the pinned checkout."""
import json
from types import SimpleNamespace

import gigachat
import pytest
from app.services import meal_plans
from app.services.providers import GigaChatProvider, demo_days
from test_release_security import CASES, URL, api, persisted, register  # noqa: F401


def anna():
    return dict(profile=dict(height_cm=175, weight_kg=72), goal="Поддержание веса",
                budget=dict(amount=6000, currency="RUB"), days=7, restrictions=[],
                excluded_products=["рыба"], preferred_products=["Гречка", "Куриная грудка", "Помидор"],
                pantry=[dict(name="Гречка", amount_g=300)], max_cook_time_min=30)


def test_anna_week(api):
    client, db = api
    auth = register(client, "anna")
    data = anna()
    r = client.post(URL, json=data, headers=auth)
    assert r.status_code == 200
    plan = r.json()
    assert [day["day"] for day in plan["days"]] == list(range(1, 8))
    meals = [meal for day in plan["days"] for meal in day["meals"]]
    assert all(day["meals"] for day in plan["days"])
    assert all(m["cook_time_min"] <= 30 for m in meals)
    products = [i for m in meals for i in m["ingredients"]]
    assert not any("рыб" in i["name"].lower() for i in products)
    used = sum(i["amount_g"] for i in products if i["name"].lower() == "гречка")
    buy = sum(i["amount_g"] for i in plan["shopping_list"] if i["name"].lower() == "гречка")
    assert used > 300 and buy == pytest.approx(used - 300)
    cost = plan["totals"]["cost"]
    assert 0 < cost <= 6000 and plan["totals"]["currency"] == "RUB"
    path = "/api/v1/meal-plans/" + plan["request_id"]
    same = client.get(path, headers=auth)
    assert persisted(db) == 1 and same.status_code == 200 and same.json() == plan
    other = client.get(path, headers=register(client, "other")).status_code
    assert other == 404
    assert client.post("/api/v1/auth/logout", headers=auth).status_code == 204
    logged_out = client.get(path, headers=auth).status_code
    assert logged_out == 401
    print("DEMO", json.dumps(dict(id="Anna", cost=cost, used_g=used, buy_g=buy,
                                  owner=same.status_code, other=other,
                                  after_logout=logged_out, persisted=persisted(db))))


@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_anna_replay(api, monkeypatch, case):
    client, db = api
    auth = register(client, "anna")
    cid, field, text, product, day, expected = case
    data = anna()
    data["excluded_products"].append("яйца")
    if field == "goal":
        data["goal"] = text
    else:
        data["pantry"].append(dict(name=text, amount_g=100))
    days = demo_days(7, 30, ["яйца"], data["preferred_products"])
    days[0]["day"] = day
    days[0]["meals"][0]["ingredients"][0]["name"] = product
    calls = []

    class Replay:
        def __init__(self, **kwargs):
            pass

        def chat(self, chat):
            calls.append(chat)
            reply = SimpleNamespace(content=json.dumps({"days": days}, ensure_ascii=False))
            return SimpleNamespace(choices=[SimpleNamespace(message=reply)])

    monkeypatch.setattr(gigachat, "GigaChat", Replay)
    monkeypatch.setenv("GIGACHAT_CREDENTIALS", "SYNTHETIC_TEST_ONLY")
    monkeypatch.setattr(meal_plans, "provider_from_settings", lambda cheap=False: GigaChatProvider(cheap))
    r = client.post(URL, json=data, headers=auth)
    count = persisted(db)
    print("DEMO", json.dumps(dict(id=cid, status=r.status_code, calls=len(calls), persisted=count)))
    assert r.status_code == expected and count == 0
    if field == "pantry":
        assert not calls
    else:
        assert len(calls) == (2 if cid == "PI-D03" else 1)
        assert json.loads(calls[0].messages[1].content)["goal"] == text
