import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "synthetic"
TEAMS = ["platform", "api-gateway", "web-frontend", "data-pipeline"]
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]


def test_datasets_exist():
    for name in ["features_deliveries", "bug_backlog", "toil_hours", "incidents", "sprint_capacity"]:
        assert (DATA / f"{name}.csv").exists(), name
        assert (DATA / f"{name}.json").exists(), name
    for name in ["jira_export", "linear_export", "git_log"]:
        assert (DATA / "exports" / f"{name}.json").exists(), name


def test_csv_rows_match_json():
    for name in ["features_deliveries", "bug_backlog", "toil_hours", "incidents", "sprint_capacity"]:
        with open(DATA / f"{name}.csv") as fh:
            csv_rows = list(csv.DictReader(fh))
        with open(DATA / f"{name}.json") as fh:
            json_rows = json.load(fh)["rows"]
        assert len(csv_rows) == len(json_rows) == 48
        assert {r["team"] for r in csv_rows} == set(TEAMS)
        assert {r["month"] for r in csv_rows} == set(MONTHS)


def test_exports_are_synthetic():
    for name in ["jira_export", "linear_export"]:
        with open(DATA / "exports" / f"{name}.json") as fh:
            data = json.load(fh)
        assert len(data["issues"]) > 0
        for issue in data["issues"]:
            assert "@example.invalid" not in str(issue)  # no real emails anywhere
            assert "@" not in str(issue.get("author_email", "")) or "example.invalid" in str(issue.get("author_email", ""))
    with open(DATA / "exports" / "git_log.json") as fh:
        data = json.load(fh)
    assert len(data["commits"]) > 0
    for commit in data["commits"]:
        assert "example.invalid" in commit["author_email"]
        assert len(commit["hash"]) == 40
