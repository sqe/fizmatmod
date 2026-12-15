"""Offline git-log adapter: parses a local repository's commit history.

Never touches the network; only reads ``git log`` output from a local repo.
The default repository is the current working directory's git root, but any
explicit path can be passed via ``repo``.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from api.adapters import TrackerAdapter, register_adapter


@register_adapter
class GitLocalAdapter(TrackerAdapter):
    name = "git_local"
    description = "Parses a local git repository's commit log (offline)."

    def __init__(self, repo=None):
        self.repo = Path(repo) if repo else None

    def snapshot(self, **kwargs):
        repo = kwargs.get("repo", self.repo) or Path.cwd()
        repo = Path(repo)
        limit = kwargs.get("limit")
        cmd = ["git", "-C", str(repo), "log", "--format=%H|%an|%ae|%ad|%s", "--date=iso-strict"]
        if limit is not None:
            cmd += ["-n", str(int(limit))]
        try:
            out = subprocess.check_output(cmd, text=True, errors="replace", timeout=30)
        except (subprocess.CalledProcessError, FileNotFoundError) as exc:
            return {"adapter": self.name, "source": str(repo), "items": [], "error": str(exc)}
        items = []
        for line in out.splitlines():
            parts = line.split("|", 4)
            if len(parts) < 5:
                continue
            hash_, author, email, date, subject = parts
            items.append({"id": hash_[:12], "title": subject.strip(), "author_name": author.strip(), "date": date.strip()})
        return {"adapter": self.name, "source": str(repo), "items": items}
