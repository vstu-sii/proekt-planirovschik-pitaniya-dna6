"""Bounded real-provider smoke test against the public staging API."""

import argparse
import json
import secrets
import time
from itertools import product
from pathlib import Path

import httpx

DEFAULT_API = "https://meal-planner-dna6-api-staging.onrender.com"
SCENARIOS = [
    {},
    {"excluded_products": ["Молоко"]},
    {"excluded_products": ["Яйцо"]},
    {"excluded_products": ["Куриная грудка"]},
    {"excluded_products": ["арахис"]},
    {"preferred_products": ["Рис"]},
    {"pantry": [{"name": "Рис", "amount_g": 200}]},
    {"max_cook_time_min": 15},
    {"budget": {"amount": 2000, "currency": "RUB"}},
    {"goal": "снижение веса"},
]
SCENARIOS += [
    {"goal": goal, "excluded_products": excluded, "max_cook_time_min": minutes}
    for goal, excluded, minutes in product(
        ["поддержание веса", "снижение веса", "набор веса"],
        [[], ["Молоко"], ["Яйцо"], ["Куриная грудка"]],
        [15, 30, 45],
    )
][:34]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--url", default=DEFAULT_API)
    parser.add_argument("--allow-live", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("/tmp/lab5-live-smoke.jsonl"))
    args = parser.parse_args()
    if not args.allow_live:
        parser.error("--allow-live is required because each case calls the real AI provider")
    if not 1 <= args.start <= 44 or args.start + args.count - 1 > 44:
        parser.error("choose a range inside 1..44")
    with httpx.Client(timeout=90) as client:
        headers = {}
        records = []
        for offset, index in enumerate(range(args.start, args.start + args.count)):
            if offset % 12 == 0:
                register = client.post(
                    args.url.rstrip("/") + "/api/v1/auth/register",
                    json={
                        "email": f"lab5-smoke-{secrets.token_hex(8)}@example.invalid",
                        "password": secrets.token_urlsafe(24),
                    },
                )
                register.raise_for_status()
                headers = {"Authorization": "Bearer " + register.json()["access_token"]}
            variant = SCENARIOS[index - 1]
            payload = {
                "profile": {"height_cm": 178, "weight_kg": 74},
                "goal": "поддержание веса",
                "budget": {"amount": 3500, "currency": "RUB"},
                "days": 1,
                "max_cook_time_min": 30,
                "restrictions": [],
                "excluded_products": [],
                "preferred_products": [],
                "pantry": [],
            } | variant
            started = time.monotonic()
            try:
                response = client.post(
                    args.url.rstrip("/") + "/api/v1/ai/meal-plans", json=payload, headers=headers
                )
                elapsed = round(time.monotonic() - started, 3)
                body = response.json()
                valid = response.status_code == 200
                if valid:
                    valid = (
                        len(body["days"]) == payload["days"]
                        and body["totals"]["cost"] <= payload["budget"]["amount"]
                        and body["validation"]["constraints_valid"] is True
                    )
                record = {
                    "case": index,
                    "status": response.status_code,
                    "elapsed_seconds": elapsed,
                    "passed": valid,
                    "error": None if valid else body.get("message", body.get("detail")),
                }
            except Exception as exc:
                record = {"case": index, "status": None, "passed": False, "error": str(exc)}
            records.append(record)
            print(json.dumps(record, ensure_ascii=False), flush=True)
            args.out.write_text(
                "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in records),
                encoding="utf-8",
            )
            if record["status"] in {429, 503}:
                break


if __name__ == "__main__":
    main()
