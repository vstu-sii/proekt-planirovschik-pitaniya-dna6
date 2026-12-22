"""Run Lab 5 and the Demo Day checks on an unmodified Delivery release."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
QA_REVISION = "d6a2a7a644953f95187913f1913ce42b73d0c1af"
TAG = "v0.6.1-demo-delivery"
COMMIT = "4f087c6ce9eef6665ab20b844cf168c0cdd1391f"
QA_SHA256 = {
    "run_release.py": "3da98cd9b96193256a6848f7bc5bdf7f9555619b8c99a8d1b7c1b8e20f6c5dc8",
    "release_eval.py": "379fbc0a76eaa04dd9dc44fb2d24dd1eff943a3317ec6117e1dc4cc108632882",
    "test_release_security.py": "3e4af2efb18356ac184ea604733a3c6e12dacbfc32927d166e1284a47c2f0047",
    "v4.jsonl": "4d1ab7e70ff38f68d10f672cf6d310f8f4dbf206572fbab479dca7051fb26cb6"
}

COURSE_TAG = "v1.0.0-course-final"
IDS = {"Anna", "PI-D01", "PI-D02", "PI-D03", "PI-I01", "PI-I02", "PI-I03"}


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="Clean release worktree")
    parser.add_argument("--qa", type=Path, default=HERE.parents[1],
                        help="Directory with Lab 5 files at " + QA_REVISION)
    parser.add_argument("--out", type=Path, required=True, help="New results directory")
    parser.add_argument("--tag", choices=(TAG, COURSE_TAG), default=TAG)
    parser.add_argument("--live", action="store_true", help="Enable real Lab 5 provider requests")
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.is_relative_to(repo) or out.exists():
        parser.error("Use a new directory outside the release checkout")
    lab5 = args.qa.resolve() / "tests/release_quality"
    dataset = args.qa.resolve() / "docs/quality/golden-dataset/v4.jsonl"
    for filename, expected in QA_SHA256.items():
        path = dataset if filename == dataset.name else lab5 / filename
        if not path.is_file() or digest(path) != expected:
            parser.error(f"Missing or changed {filename}. Use --qa with Lab 5 at {QA_REVISION}")
    sys.path.insert(0, str(lab5))
    from run_release import git, status_xml

    if git(repo, "rev-parse", "HEAD") != COMMIT:
        parser.error("Expected release commit " + COMMIT)
    # The inherited Lab 5 runner also requires the original demo tag.
    refs = {}
    names = [TAG]
    if args.tag == COURSE_TAG or git(repo, "tag", "--list", COURSE_TAG):
        names.append(COURSE_TAG)
    for name in names:
        try:
            refs[name] = git(repo, "rev-parse", "--verify", f"refs/tags/{name}^{{commit}}")
        except subprocess.CalledProcessError:
            parser.error("Missing tag " + name + ". Fetch origin --tags first.")
        if refs[name] != COMMIT:
            parser.error("Unexpected commit for " + name)
    if git(repo, "status", "--porcelain", "--untracked-files=all"):
        parser.error("Release checkout must be clean")

    cases = [json.loads(s) for s in dataset.read_text(encoding="utf-8-sig").splitlines() if s.strip()]
    if len(cases) != 54 or len({c["id"] for c in cases}) != 54:
        parser.error("The frozen v4 suite must contain 54 distinct cases")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTEST_ADDOPTS", None)
    if not args.live:
        env = {k: v for k, v in env.items() if not k.startswith("GIGACHAT_")}
    cmd = [sys.executable, str(lab5 / "run_release.py"), "--repo", str(repo),
           "--dataset", str(dataset), "--out", str(out)]
    gate = subprocess.run(cmd + (["--live"] if args.live else []), env=env, check=False)
    verdict_path = out / "release-verdict.json"
    if not verdict_path.is_file():
        return gate.returncode or 2
    verdict = json.loads(verdict_path.read_text(encoding="utf-8"))
    for name in list(env):
        if name.startswith("GIGACHAT_") or name in {"LLM_API_KEY", "USER_API_KEYS"}:
            env.pop(name)
    env.update(PYTHONPATH=os.pathsep.join([str(repo / "backend"), str(lab5)]),
               DATABASE_URL="sqlite://", AI_PROVIDER="demo", APP_ENV="development",
               TRACE_COLLECTOR_URL="", USER_API_KEYS="")
    xml = out / "demo.xml"
    test = HERE / "test_demo_day.py"
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-s", "--tb=short",
                             str(test), "--junitxml=" + str(xml)],
                            env=env, cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            encoding="utf-8", errors="replace", check=False)
    (out / "demo.log").write_text(result.stdout, encoding="utf-8")
    tests = status_xml(xml)
    rows = [json.loads(line.split("DEMO ", 1)[1]) for line in result.stdout.splitlines()
            if "DEMO {" in line]
    ok = (result.returncode == 0 and len(tests) == len(rows) == len(IDS)
          and {row["id"] for row in rows} == IDS and set(tests.values()) == {"pass"})
    clean = (not git(repo, "status", "--porcelain", "--untracked-files=all")
             and git(repo, "rev-parse", "HEAD") == COMMIT)
    passed = (ok and clean and args.live and gate.returncode == 0
              and verdict.get("passed") is True and verdict.get("commit") == COMMIT)
    files = [Path(__file__), test, lab5 / "run_release.py", lab5 / "release_eval.py",
             lab5 / "test_release_security.py"]
    hashes = {p.name: digest(p) for p in files}
    summary = dict(selected_tag=args.tag, verified_refs=refs, clean_after=clean,
                   qa_inputs_pinned_to=QA_REVISION, dataset_sha256_lf=digest(dataset),
                   scripts_sha256_lf=hashes, release=verdict, controlled_demo=rows,
                   demo_tests=tests, demo_exit=result.returncode, demo_passed=ok,
                   release_exit=gate.returncode, passed=passed)
    (out / "demo-result.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False)
                                         + "\n", encoding="utf-8")
    print("Controlled checks passed:", ok, "Overall release approved:", passed)
    print("Evidence:", out / "demo-result.json")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
