
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Collection

DESK = Path(__file__).resolve().parents[1] / "assets" / "desk"
SKINS_DIR = DESK / "skins"


@dataclass(frozen=True, slots=True)
class Skin:
    """Visual appearance and capabilities of a desktop character."""

    id: str
    name: str
    folder: Path
    can_talk: bool = True
    secret: bool = False
    mini: str = ""


SKINS = (
    Skin("capri", "Capri", SKINS_DIR / "capri"),
    Skin(
        "watcher",
        "Watcher",
        SKINS_DIR / "watcher",
        can_talk=False,
        secret=True,
        mini="watcher.png",
    ),
)

DEFAULT = "capri"

# Build a lookup table once instead of scanning the tuple on every call.
_SKINS_BY_ID = {skin.id: skin for skin in SKINS}

if len(_SKINS_BY_ID) != len(SKINS):
    raise ValueError("Skin IDs must be unique")

if DEFAULT not in _SKINS_BY_ID:
    raise ValueError(f"Default skin {DEFAULT!r} is not registered")


def get(skin_id: str | None) -> Skin:
    """Return the requested skin or the default for unknown IDs."""
    return _SKINS_BY_ID.get(skin_id or "", _SKINS_BY_ID[DEFAULT])


def label(skin: Skin, seen: Collection[str]) -> str:
    """Hide secret skins until they have been unlocked."""
    if skin.secret and skin.id not in seen:
        return "???"
    return skin.name
