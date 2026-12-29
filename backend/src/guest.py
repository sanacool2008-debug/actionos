"""Optional request context. Device processes always use the default None."""
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
import secrets
import time


@dataclass
class Guest:
    database: Path
    screen: dict = field(default_factory=lambda: dict(tab="home", page=0, event=secrets.token_hex(8)))
    image: tuple | None = None
    briefing: tuple | None = None
    created: float = field(default_factory=time.monotonic)
    requests: int = 0
    busy: bool = False


active: ContextVar[Guest | None] = ContextVar("actionos_guest", default=None)
