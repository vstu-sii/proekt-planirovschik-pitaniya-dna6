"""Bounded HTTP load probe for Lab 5. Use staging with a disposable user key."""

import argparse
import json
import os
import statistics
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

PLAN = {
    "profile": {"height_cm": 178, "weight_kg": 78},
    "goal": "поддержание веса",
    "budget": {"amount": 3500, "currency": "RUB"},
    "days": 1,
    "restrictions": [],
    "excluded_products": ["арахис"],
    "pantry": [],
    "max_cook_time_min": 30,
}


def call(
    base_url: str, scenario: str, api_key: str, timeout: float, plan_id: str
) -> tuple[int, float]:
    if scenario == "health":
        path, body = "/health", None
    elif scenario == "read":
        path, body = f"/api/v1/meal-plans/{plan_id}", None
    else:
        path, body = "/api/v1/ai/meal-plans", json.dumps(PLAN).encode()
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    request = Request(base_url.rstrip("/") + path, data=body, headers=headers)
    started = time.monotonic()
    try:
        with urlopen(request, timeout=timeout) as response:
            response.read()
            status = response.status
    except HTTPError as exc:
        status = exc.code
    except (URLError, TimeoutError):
        status = 0
    return status, time.monotonic() - started


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--scenario", choices=["health", "plan", "read"], default="health")
    parser.add_argument("--plan-id", default="", help="UUID of an existing plan for read scenario")
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--requests", type=int, default=10)
    parser.add_argument("--timeout", type=float, default=35)
    parser.add_argument("--allow-generation", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.concurrency <= 256 or not 1 <= args.requests <= 256:
        parser.error("concurrency must be 1..256 and requests 1..256")
    if args.scenario == "plan" and not args.allow_generation:
        parser.error("plan traffic requires --allow-generation")
    if args.scenario == "read":
        try:
            args.plan_id = str(uuid.UUID(args.plan_id))
        except ValueError:
            parser.error("read scenario requires a valid --plan-id UUID")
    started = time.monotonic()
    api_key = os.getenv("LOAD_API_KEY", "")
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        samples = list(
            pool.map(
                lambda _: call(args.url, args.scenario, api_key, args.timeout, args.plan_id),
                range(args.requests),
            )
        )
    duration = time.monotonic() - started
    latencies = sorted(elapsed for _, elapsed in samples)
    statuses = Counter(str(status) for status, _ in samples)
    print(
        json.dumps(
            {
                "scenario": args.scenario,
                "concurrency": args.concurrency,
                "requests": args.requests,
                "statuses": statuses,
                "success_rate": round(sum(200 <= s < 300 for s, _ in samples) / len(samples), 3),
                "throughput_rps": round(len(samples) / duration, 3),
                "p50_seconds": round(statistics.median(latencies), 3),
                "p95_seconds": round(latencies[max(0, int(len(latencies) * 0.95 + 0.999) - 1)], 3),
                "elapsed_seconds": round(duration, 3),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
