"""Shared data store for the TVTask skills, agents and local dashboard.

Use `Store` for every read and write, so the rules on history, decisions and
deletion hold no matter who calls it.
"""

from .base import LogError
from .store import Store

__all__ = ["LogError", "Store"]
