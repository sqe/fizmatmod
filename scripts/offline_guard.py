#!/usr/bin/env python3
"""Offline guard: block all non-loopback network connections.

Installing this module monkeypatches ``socket`` so that any attempt to open a
connection to a non-loopback address raises ``OfflineGuardError``. Loopback
(127.0.0.1, ::1) connections are allowed so the local API and tests can run.
"""
from __future__ import annotations

import socket

_ALLOWED = {"127.0.0.1", "::1", "localhost"}
_original_socket = socket.socket
_original_create_connection = socket.create_connection
_installed = False


class OfflineGuardError(RuntimeError):
    pass


def _is_loopback(host):
    if host is None:
        return False
    h = str(host).lower()
    if h in _ALLOWED:
        return True
    try:
        ip = socket.gethostbyname(h)
        return ip in _ALLOWED
    except Exception:
        return False


class _GuardedSocket(socket.socket):
    def connect(self, address):
        host = address[0] if isinstance(address, tuple) else address
        if not _is_loopback(host):
            raise OfflineGuardError(f"blocked outbound connection to {host!r} (offline mode)")
        return super().connect(address)

    def connect_ex(self, address):
        host = address[0] if isinstance(address, tuple) else address
        if not _is_loopback(host):
            raise OfflineGuardError(f"blocked outbound connection to {host!r} (offline mode)")
        return super().connect_ex(address)


def _guarded_create_connection(address, *args, **kwargs):
    host = address[0] if isinstance(address, tuple) else address
    if not _is_loopback(host):
        raise OfflineGuardError(f"blocked outbound connection to {host!r} (offline mode)")
    return _original_create_connection(address, *args, **kwargs)


def install():
    global _installed
    if _installed:
        return
    socket.socket = _GuardedSocket
    # Also guard the higher-level helper that creates raw connections.
    socket.create_connection = _guarded_create_connection
    _installed = True


def uninstall():
    global _installed
    if not _installed:
        return
    socket.socket = _original_socket
    socket.create_connection = _original_create_connection
    _installed = False
