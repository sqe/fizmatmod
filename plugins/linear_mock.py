"""Offline mock Linear adapter: reads a synthetic Linear-style export (JSON).

The committed dataset in ``data/synthetic/exports/linear_export.json`` is a
fully synthetic mock export; this adapter normalizes it to the common schema.
"""
from __future__ import annotations

import json
from pathlib import Path

from api.adapters import TrackerAdapter, register_adapter

DEFAULT_EXPORT = Path(__file__).resolve().parent.parent / "data" / "synthetic" / "exports" / "linear_export.json"


@register_adapter
class LinearMockAdapter(TrackerAdapter):
    name = "linear_mock"
    description = "Reads a synthetic Linear-style export (JSON) and normalizes it."

    def __init__(self, path=None):
        self.path = Path(path) if path else DEFAULT_EXPORT

    def snapshot(self, **kwargs):
        path = Path(kwargs.get("path", self.path))
        if not path.exists():
            return {"adapter": self.name, "source": str(path), "items": [], "error": f"export not found: {path}"}
        data = json.loads(path.read_text())
        items = []
        for issue in data.get("issues", []):
            items.append({
                "id": issue.get("id"),
                "title": issue.get("name") or issue.get("title"),
                "state": issue.get("state"),
                "priority": issue.get("priority"),
                "team": issue.get("team"),
                "created_at": issue.get("created_at"),
            })
        limit = kwargs.get("limit")
        if limit is not None:
            items = items[: int(limit)]
        return {"adapter": self.name, "source": str(path), "items": items}
