"""
Work-order catalog and saved recipes for the analog watch MES.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

COMPONENT_NAMES = ("case", "dial", "movement", "hands", "crystal", "strap")

BASE_DEFECT_RATE = {
    "case": 0.05,
    "dial": 0.04,
    "movement": 0.06,
    "hands": 0.05,
    "crystal": 0.03,
    "strap": 0.05,
}

PART_CATALOG = {
    "case": {
        "Stainless Steel Case": 1.0,
        "Titanium Case": 0.7,
        "Gold-Plated Case": 0.5,
    },
    "dial": {
        "Classic Ivory Dial": 1.0,
        "Midnight Blue Dial": 0.8,
        "Skeleton Dial": 1.2,
    },
    "movement": {
        "Quartz Movement": 1.0,
        "Automatic Movement": 1.1,
        "Chronometer Movement": 0.45,
    },
    "hands": {
        "Classic Hands": 1.0,
        "Luminous Hands": 0.8,
        "Polished Hands": 0.7,
    },
    "crystal": {
        "Mineral Crystal": 1.0,
        "Sapphire Crystal": 0.55,
    },
    "strap": {
        "Leather Strap": 1.0,
        "Steel Bracelet": 0.8,
        "Rubber Strap": 0.9,
    },
}

DEFAULT_PARTS = {
    "case": "Stainless Steel Case",
    "dial": "Classic Ivory Dial",
    "movement": "Quartz Movement",
    "hands": "Classic Hands",
    "crystal": "Mineral Crystal",
    "strap": "Leather Strap",
}

PRESETS_FILE = Path(__file__).with_name("watch_presets.json")

_BUILTIN_PRESETS = {
    "Classic Dress Watch": dict(DEFAULT_PARTS),
    "Sport Chronometer": {
        "case": "Titanium Case",
        "dial": "Midnight Blue Dial",
        "movement": "Chronometer Movement",
        "hands": "Luminous Hands",
        "crystal": "Sapphire Crystal",
        "strap": "Rubber Strap",
    },
    "Gold Automatic": {
        "case": "Gold-Plated Case",
        "dial": "Classic Ivory Dial",
        "movement": "Automatic Movement",
        "hands": "Polished Hands",
        "crystal": "Sapphire Crystal",
        "strap": "Leather Strap",
    },
}


@dataclass
class WorkOrder:
    """A named production batch with a target and chosen component variants."""

    order_number: int
    name: str
    quantity: int
    parts: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_PARTS))

    def part(self, component: str) -> str:
        return self.parts.get(component, DEFAULT_PARTS[component])

    def defect_multiplier(self, component: str) -> float:
        return PART_CATALOG[component].get(self.part(component), 1.0)

    def multipliers(self) -> dict[str, float]:
        return {
            component: self.defect_multiplier(component)
            for component in COMPONENT_NAMES
        }

    def parts_summary(self) -> str:
        return "  |  ".join(
            f"{component.title()}: {self.part(component)}"
            for component in COMPONENT_NAMES
        )


def load_presets() -> dict[str, dict[str, str]]:
    """Return built-in recipes overlaid with user-saved watch recipes."""
    presets = {name: dict(parts) for name, parts in _BUILTIN_PRESETS.items()}
    if PRESETS_FILE.exists():
        with PRESETS_FILE.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, dict):
            raise ValueError(f"Invalid watch preset data in {PRESETS_FILE}")
        for name, parts in data.items():
            if not isinstance(name, str) or not isinstance(parts, dict):
                raise ValueError(f"Invalid watch preset entry in {PRESETS_FILE}")
            presets[name] = {
                component: parts.get(component, DEFAULT_PARTS[component])
                for component in COMPONENT_NAMES
            }
    return presets


def save_preset(name: str, parts: dict[str, str]) -> None:
    name = name.strip()
    if not name:
        raise ValueError("Preset name cannot be empty")
    presets = load_presets()
    presets[name] = {
        component: parts.get(component, DEFAULT_PARTS[component])
        for component in COMPONENT_NAMES
    }
    with PRESETS_FILE.open("w", encoding="utf-8") as file:
        json.dump(presets, file, indent=2)


def delete_preset(name: str) -> None:
    presets = load_presets()
    if name in presets:
        del presets[name]
        with PRESETS_FILE.open("w", encoding="utf-8") as file:
            json.dump(presets, file, indent=2)


def default_work_orders() -> list[WorkOrder]:
    presets = load_presets()
    return [
        WorkOrder(1, "Classic Dress Watch", 10,
                  dict(presets["Classic Dress Watch"])),
        WorkOrder(2, "Sport Chronometer", 10,
                  dict(presets["Sport Chronometer"])),
        WorkOrder(3, "Gold Automatic", 10,
                  dict(presets["Gold Automatic"])),
    ]
