"""Prepare fresh, isolated demo accounts and saved plans through the public API.

Each run creates new accounts instead of deleting other users' data. The previous
demo accounts remain in PostgreSQL; only the credentials file is replaced.
"""

import argparse
import json
import os
import secrets
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEFAULT_API = "https://meal-planner-dna6-api-staging.onrender.com"
DEFAULT_CREDENTIALS = Path(__file__).resolve().parents[1] / ".demo-credentials.json"


def request(api_url: str, path: str, payload: dict | None = None, token: str = "") -> dict:
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    call = Request(api_url.rstrip("/") + path, data=body, headers=headers)
    try:
        with urlopen(call, timeout=90) as response:
            raw = response.read()
            return json.loads(raw) if raw else {}
    except HTTPError as exc:
        try:
            error = json.loads(exc.read())
            code = error.get("error", "unknown")
            request_id = error.get("request_id", "unknown")
        except (ValueError, AttributeError):
            code, request_id = "unknown", "unknown"
        raise RuntimeError(f"{path}: HTTP {exc.code}, {code}, request_id={request_id}") from exc
    except URLError as exc:
        raise RuntimeError(f"{path}: API недоступен ({type(exc.reason).__name__})") from exc


def plan_payload(goal: str, budget: int, excluded: list[str]) -> dict:
    return {
        "profile": {"height_cm": 178, "weight_kg": 78},
        "goal": goal,
        "budget": {"amount": budget, "currency": "RUB"},
        "days": 1,
        "restrictions": [],
        "excluded_products": excluded,
        "preferred_products": [],
        "pantry": [],
        "max_cook_time_min": 30,
    }


def write_credentials(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=".demo-", delete=False
    ) as temporary:
        os.chmod(temporary.name, 0o600)
        json.dump(value, temporary, ensure_ascii=False, indent=2)
        temporary.write("\n")
        temporary_path = Path(temporary.name)
    os.replace(temporary_path, path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", default=os.getenv("DEMO_API_URL", DEFAULT_API))
    parser.add_argument("--credentials-file", type=Path, default=DEFAULT_CREDENTIALS)
    args = parser.parse_args()
    if not (args.api_url.startswith("https://") or args.api_url.startswith("http://localhost:")):
        parser.error("Production API must use HTTPS")

    health = request(args.api_url, "/health")
    if health.get("status") != "ok":
        raise RuntimeError("API health check failed")

    suffix = datetime.now(UTC).strftime("%Y%m%d%H%M%S") + secrets.token_hex(3)
    accounts = []
    cases = [
        ("presenter", [plan_payload("поддержание веса", 3500, ["арахис"]),
                        plan_payload("снижение веса", 3000, [])]),
        ("backup", [plan_payload("поддержание веса", 4000, [])]),
    ]
    for label, plans in cases:
        email = f"demo-{label}-{suffix}@example.invalid"
        password = secrets.token_urlsafe(24)
        session = request(args.api_url, "/api/v1/auth/register", {"email": email, "password": password})
        token = session["access_token"]
        plan_ids = []
        for payload in plans:
            # A generated plan may fail deterministic validation on one model response.
            # Retry once, then fail visibly instead of disguising the error as demo data.
            for attempt in range(2):
                try:
                    result = request(args.api_url, "/api/v1/ai/meal-plans", payload, token)
                    plan_ids.append(result["request_id"])
                    break
                except RuntimeError as exc:
                    if attempt or "HTTP 422" not in str(exc):
                        raise
        accounts.append({"role": label, "email": email, "password": password, "plan_ids": plan_ids})
        print(f"{label}: account ready; {len(plan_ids)} saved plan(s)")

    write_credentials(args.credentials_file, {"created_at": datetime.now(UTC).isoformat(),
                                              "api_url": args.api_url, "accounts": accounts})
    print(f"Credentials saved with mode 0600: {args.credentials_file}")


if __name__ == "__main__":
    main()
