"""Decoupled TrackerAdapter plugin interface.

Every adapter implements the same contract so the API can treat Git logs, Jira
exports and Linear exports uniformly. Adapters are pure offline readers: they
never touch the network, never read credentials, and only parse local files or
a local git repository.
"""
from __future__ import annotations

import abc
from typing import Any


class TrackerAdapter(abc.ABC):
    """Contract every offline tracker adapter must implement."""

    name: str = "base"
    description: str = "Base tracker adapter contract."

    @abc.abstractmethod
    def snapshot(self, **kwargs) -> dict[str, Any]:
        """Return a normalized snapshot of the tracker data.

        The returned dict must contain at least:
          - ``adapter`` (str): the adapter name
          - ``source`` (str): where the data came from (file path or repo path)
          - ``items`` (list[dict]): normalized records, each with at least
            ``id`` and ``title`` keys.
        """
        raise NotImplementedError

    def validate(self, snapshot: dict[str, Any]) -> bool:
        """Sanity-check a snapshot against the contract."""
        if not isinstance(snapshot, dict):
            return False
        if "adapter" not in snapshot or "source" not in snapshot:
            return False
        items = snapshot.get("items")
        if not isinstance(items, list):
            return False
        for it in items:
            if not isinstance(it, dict) or "id" not in it:
                return False
        return True


_REGISTRY: dict[str, type] = {}


def register_adapter(cls):
    """Class decorator that registers an adapter under its ``name``."""
    if not issubclass(cls, TrackerAdapter):
        raise TypeError("adapter must subclass TrackerAdapter")
    _REGISTRY[cls.name] = cls
    return cls


def get_adapter(name: str) -> TrackerAdapter:
    if name not in _REGISTRY:
        raise KeyError(f"unknown adapter {name!r}; registered: {sorted(_REGISTRY)}")
    return _REGISTRY[name]()


def list_adapters() -> list[dict[str, str]]:
    return [{"name": name, "description": cls.description} for name, cls in sorted(_REGISTRY.items())]
