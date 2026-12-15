"""Offline mock Jira adapter: reads a synthetic Jira-style export (JSON or CSV).

The committed dataset in ``data/synthetic/exports/jira_export.json`` is a fully
synthetic mock export; this adapter normalizes it to the common tracker schema.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from api.adapters import TrackerAdapter, register_adapter

DEFAULT_EXPORT = Path(__file__).resolve().parent.parent / "data" / "synthetic" / "exports" / "jira_export.json"


@register_adapter
class JiraMockAdapter(TrackerAdapter):
    name = "jira_mock"
    description = "Reads a synthetic Jira-style export (JSON/CSV) and normalizes it."

    def __init__(self, path=None):
        self.path = Path(path) if path else DEFAULT_EXPORT

    def snapshot(self, **kwargs):
        path = Path(kwargs.get("path", self.path))
        if not path.exists():
            return {"adapter": self.name, "source": str(path), "items": [], "error": f"export not found: {path}"}
        items = []
        if path.suffix.lower() == ".json":
            data = json.loads(path.read_text())
            for issue in data.get("issues", []):
                items.append({
                    "id": issue.get("key") or issue.get("id"),
                    "title": issue.get("summary") or issue.get("title"),
                    "status": issue.get("status"),
                    "priority": issue.get("priority"),
                    "team": issue.get("team"),
                    "created_at": issue.get("created_at"),
                })
        elif path.suffix.lower() == ".csv":
            with open(path, newline="") as fh:
                for row in csv.DictReader(fh):
                    items.append({
                        "id": row.get("key") or row.get("id"),
                        "title": row.get("summary") or row.get("title"),
                        "status": row.get("status"),
                        "priority": row.get("priority"),
                        "team": row.get("team"),
                        "created_at": row.get("created_at"),
                    })
        else:
            return {"adapter": self.name, "source": str(path), "items": [], "error": f"unsupported format: {path.suffix}"}
        limit = kwargs.get("limit")
        if limit is not None:
            items = items[: int(limit)]
        return {"adapter": self.name, "source": str(path), "items": items}
