"""Run inherited Lab 5 gates plus controlled checks of Product's demo scenario."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB5 = HERE.parent / "release_quality"
sys.path.insert(0, str(LAB5))
from run_release import COMMIT, TAG, git, status_xml  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--live", action="store_true", help="Opt in to Lab 5 provider requests")
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.is_relative_to(repo) or out.exists():
        parser.error("Use a new directory outside the release checkout")
    if git(repo, "rev-parse", "HEAD") != COMMIT or git(repo, "rev-parse", f"refs/tags/{TAG}^{{commit}}") != COMMIT:
        parser.error("Unexpected demo tag or commit")
    if git(repo, "status", "--porcelain", "--untracked-files=all"):
        parser.error("Release checkout must be clean")
    dataset = HERE.parents[1] / "docs/quality/golden-dataset/v4.jsonl"
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    cmd = [sys.executable, str(LAB5 / "run_release.py"), "--repo", str(repo),
           "--dataset", str(dataset), "--out", str(out)]
    gate = subprocess.run(cmd + (["--live"] if args.live else []), env=env)
    if not (out / "release-verdict.json").exists():
        return gate.returncode or 2
    verdict = json.loads((out / "release-verdict.json").read_text(encoding="utf-8"))
    for name in list(env):
        if name.startswith("GIGACHAT_") or name in {"LLM_API_KEY", "USER_API_KEYS"}:
            env.pop(name)
    env.update(PYTHONPATH=os.pathsep.join([str(repo / "backend"), str(LAB5)]),
               DATABASE_URL="sqlite://", AI_PROVIDER="demo", APP_ENV="development",
               TRACE_COLLECTOR_URL="", USER_API_KEYS="")
    xml = out / "demo.xml"
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-s", "--tb=short",
                             str(HERE / "test_demo_day.py"), "--junitxml=" + str(xml)],
                            env=env, cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            encoding="utf-8", errors="replace")
    (out / "demo.log").write_text(result.stdout, encoding="utf-8")
    tests = status_xml(xml)
    rows = [json.loads(line.split("DEMO ", 1)[1]) for line in result.stdout.splitlines()
            if "DEMO {" in line]
    ok = result.returncode == 0 and len(tests) == 7 and set(tests.values()) == {"pass"}
    passed = ok and gate.returncode == 0 and verdict["passed"] is True
    summary = dict(release=verdict, controlled_demo=rows, demo_tests=tests,
                   demo_exit=result.returncode, release_exit=gate.returncode, passed=passed)
    (out / "demo-result.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False)
                                         + "\n", encoding="utf-8")
    print("Controlled tests:", tests, "Overall:", passed)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
