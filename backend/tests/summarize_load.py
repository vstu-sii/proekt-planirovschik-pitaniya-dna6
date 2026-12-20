"""Summarize bounded staging probes and enforce the minimum demo load."""

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--gate-concurrency", type=int, default=2)
    args = parser.parse_args()

    rows = []
    for path in sorted(args.directory.glob("*-c*.json")):
        result = json.loads(path.read_text())
        required_fields = {
            "scenario",
            "concurrency",
            "statuses",
            "requests",
            "success_rate",
            "p95_seconds",
            "throughput_rps",
        }
        if not required_fields <= result.keys():
            raise SystemExit(f"Invalid load result: {path}")
        rows.append(result)
    if not rows:
        raise SystemExit("No load result files found")

    lines = [
        "### Lab 5 staging load: PostgreSQL + HTTP model stub",
        "",
        "| Scenario | Parallel | Requests | HTTP statuses | Success | p95 | RPS |",
        "|---|---:|---:|---|---:|---:|---:|",
    ]
    for result in sorted(rows, key=lambda row: (row["scenario"], row["concurrency"])):
        statuses = ", ".join(
            f"{status}: {count}" for status, count in sorted(result["statuses"].items())
        )
        lines.append(
            f"| {result['scenario']} | {result['concurrency']} | "
            f"{result['requests']} | {statuses} | {result['success_rate']:.1%} | "
            f"{result['p95_seconds']:.3f}s | {result['throughput_rps']:.2f} |"
        )

    plans = sorted(
        (row for row in rows if row["scenario"] == "plan"),
        key=lambda row: row["concurrency"],
    )
    failed = next(
        (row for row in plans if row["success_rate"] < 1 or row["p95_seconds"] > 10),
        None,
    )
    lines.extend(["", "Generation profile boundary: "])
    if failed:
        lines[-1] += (
            f"first observed failure at concurrency {failed['concurrency']} "
            "(HTTP success <100% or p95 >10s). Confirm in a repeated run."
        )
    elif plans:
        lines[-1] += (
            f"not reached through concurrency {plans[-1]['concurrency']} "
            "with 40 requests per step; this is not the absolute system limit."
        )
    else:
        lines[-1] += "not measured."
    lines.extend(
        [
            "",
            "This is an ephemeral GitHub runner with a mock model. "
            "It does not establish production latency, real LLM throughput, or 7-day uptime.",
            "",
        ]
    )
    report = "\n".join(lines)
    print(report)
    with args.summary.open("a") as summary:
        summary.write(report)

    required = {1, args.gate_concurrency}
    measured = {row["concurrency"] for row in plans}
    if not required.issubset(measured):
        raise SystemExit(f"Missing baseline load steps: {sorted(required - measured)}")
    if any(
        row["success_rate"] < 1 or row["p95_seconds"] > 10
        for row in plans
        if row["concurrency"] in required
    ):
        raise SystemExit("Baseline staging load did not meet 100% success and p95 <=10s")


if __name__ == "__main__":
    main()
