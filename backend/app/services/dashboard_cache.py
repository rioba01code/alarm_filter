import threading
from typing import Any, Optional

_lock = threading.Lock()
_cached_dashboard: Optional[dict[str, Any]] = None
_version: int = 0


def set_cached_dashboard(dashboard: dict[str, Any]) -> None:
    global _cached_dashboard, _version
    with _lock:
        _cached_dashboard = dashboard
        _version += 1


def get_cached_dashboard() -> tuple[Optional[dict[str, Any]], int]:
    with _lock:
        return _cached_dashboard, _version
