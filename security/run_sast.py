import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SAST_PATHS = ["main.py"]
CONTROL_FIXTURE = "security/fixtures/intentional_eval.py"


def run_bandit(paths: list[str]) -> list[dict[str, Any]]:
    result = subprocess.run(
        [sys.executable, "-m", "bandit", "-q", "-r", *paths, "-f", "json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode not in (0, 1):
        raise SystemExit(f"Bandit execution failed:\n{result.stderr}")
    report = json.loads(result.stdout)
    if report["errors"]:
        raise SystemExit(f"Bandit reported scan errors:\n{report['errors']}")
    return report["results"]


def verify_control() -> None:
    findings = run_bandit([CONTROL_FIXTURE])
    if not any(finding["test_id"] == "B307" for finding in findings):
        raise SystemExit("Bandit did not detect the expected eval() control (B307)")
    print("Positive control passed: Bandit detected intentional eval() (B307).")


def scan_project() -> None:
    findings = run_bandit(SAST_PATHS)
    blocking = [finding for finding in findings if finding["issue_severity"] == "HIGH"]
    warnings = [finding for finding in findings if finding["issue_severity"] != "HIGH"]

    for finding in warnings:
        print(
            "::warning "
            f"file={finding['filename']},line={finding['line_number']}::"
            f"{finding['test_id']} {finding['issue_severity']}: "
            f"{finding['issue_text']}"
        )
    for finding in blocking:
        print(
            "::error "
            f"file={finding['filename']},line={finding['line_number']}::"
            f"{finding['test_id']} HIGH: {finding['issue_text']}"
        )

    print(
        f"Bandit completed: {len(blocking)} high-severity finding(s), "
        f"{len(warnings)} lower-severity finding(s)."
    )
    if blocking:
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-control", action="store_true")
    args = parser.parse_args()
    if args.verify_control:
        verify_control()
    else:
        scan_project()


if __name__ == "__main__":
    main()
