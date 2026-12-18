"""
watch_production_line.py
========================
A small, queue-based simulation of an analog watch production line.
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
from enum import Enum, auto
from typing import Deque, Optional


class Quality(Enum):
    OK = auto()
    DEFECTIVE = auto()


@dataclass
class Component:
    name: str
    serial: int
    quality: Quality = Quality.OK


@dataclass
class Watch:
    serial: int
    case: Optional[Component] = None
    dial: Optional[Component] = None
    movement: Optional[Component] = None
    hands: Optional[Component] = None
    crystal: Optional[Component] = None
    strap: Optional[Component] = None
    quality: Quality = Quality.OK
    calibrated: bool = False
    packaged: bool = False

    def is_complete(self) -> bool:
        return all((
            self.case, self.dial, self.movement,
            self.hands, self.crystal, self.strap,
        ))


class Station(ABC):
    def __init__(self, name: str, defect_rate: float = 0.0):
        self.name = name
        self.defect_rate = defect_rate
        self.processed = 0
        self.rejected = 0

    @abstractmethod
    def process(self, item):
        ...

    def _maybe_defect(self) -> Quality:
        return (
            Quality.DEFECTIVE
            if random.random() < self.defect_rate
            else Quality.OK
        )

    def log(self, message: str) -> None:
        print(f"[{self.name:<18}] {message}")


class ComponentMaker(Station):
    def __init__(self, component_name: str, defect_rate: float = 0.05):
        super().__init__(name=f"Make {component_name}", defect_rate=defect_rate)
        self.component_name = component_name
        self._counter = 0

    def process(self, _ignored=None) -> Component:
        self._counter += 1
        self.processed += 1
        component = Component(
            name=self.component_name,
            serial=self._counter,
            quality=self._maybe_defect(),
        )
        self.log(
            f"produced {component.name}#{component.serial} "
            f"-> {component.quality.name}"
        )
        return component


class QualityControl(Station):
    def process(self, component: Component) -> Optional[Component]:
        self.processed += 1
        if component.quality is Quality.DEFECTIVE:
            self.rejected += 1
            self.log(f"REJECT {component.name}#{component.serial}")
            return None
        self.log(f"pass   {component.name}#{component.serial}")
        return component


class AssemblyStation(Station):
    def __init__(self, defect_rate: float = 0.02):
        super().__init__(name="Assembly", defect_rate=defect_rate)
        self._counter = 0

    def process(self, parts: dict[str, Component]) -> Watch:
        self._counter += 1
        self.processed += 1
        watch = Watch(
            serial=self._counter,
            case=parts["case"],
            dial=parts["dial"],
            movement=parts["movement"],
            hands=parts["hands"],
            crystal=parts["crystal"],
            strap=parts["strap"],
            quality=self._maybe_defect(),
        )
        self.log(f"assembled Watch#{watch.serial} -> {watch.quality.name}")
        return watch


class TimekeepingTest(Station):
    """Checks the assembled movement and calibrates the watch."""

    def __init__(self, defect_rate: float = 0.04):
        super().__init__(name="Timekeeping", defect_rate=defect_rate)

    def process(self, watch: Watch) -> Optional[Watch]:
        self.processed += 1
        if self._maybe_defect() is Quality.DEFECTIVE:
            self.rejected += 1
            self.log(f"REJECT Watch#{watch.serial} - rate outside tolerance")
            return None
        watch.calibrated = True
        self.log(f"calibrated Watch#{watch.serial} - rate within tolerance")
        return watch


class FinalInspection(Station):
    def process(self, watch: Watch) -> Optional[Watch]:
        self.processed += 1
        if not watch.is_complete() or watch.quality is Quality.DEFECTIVE:
            self.rejected += 1
            self.log(f"REJECT Watch#{watch.serial}")
            return None
        if not watch.calibrated:
            self.rejected += 1
            self.log(f"REJECT Watch#{watch.serial} - not calibrated")
            return None
        self.log(f"pass   Watch#{watch.serial}")
        return watch


class Packaging(Station):
    def __init__(self):
        super().__init__(name="Packaging")

    def process(self, watch: Watch) -> Watch:
        self.processed += 1
        watch.packaged = True
        self.log(f"boxed Watch#{watch.serial}")
        return watch


class ProductionLine:
    COMPONENT_NAMES = ("case", "dial", "movement", "hands", "crystal", "strap")

    def __init__(self):
        self.makers = {name: ComponentMaker(name) for name in self.COMPONENT_NAMES}
        self.qcs = {
            name: QualityControl(name=f"QC {name}")
            for name in self.COMPONENT_NAMES
        }
        self.bins: dict[str, Deque[Component]] = {
            name: deque() for name in self.COMPONENT_NAMES
        }
        self.assembly = AssemblyStation()
        self.timekeeping = TimekeepingTest()
        self.final_qc = FinalInspection(name="Final QC")
        self.packaging = Packaging()
        self.shipped: list[Watch] = []

    def _refill_bins(self) -> None:
        for name in self.COMPONENT_NAMES:
            while not self.bins[name]:
                raw = self.makers[name].process()
                inspected = self.qcs[name].process(raw)
                if inspected is not None:
                    self.bins[name].append(inspected)

    def _assemble_one(self) -> Optional[Watch]:
        parts = {name: self.bins[name].popleft() for name in self.COMPONENT_NAMES}
        watch = self.assembly.process(parts)
        watch = self.timekeeping.process(watch)
        if watch is None:
            return None
        watch = self.final_qc.process(watch)
        if watch is None:
            return None
        return self.packaging.process(watch)

    def run(self, target: int) -> None:
        if target < 0:
            raise ValueError("target must be zero or greater")
        print(f"\n=== Starting production: target = {target} watches ===\n")
        while len(self.shipped) < target:
            self._refill_bins()
            watch = self._assemble_one()
            if watch is not None:
                self.shipped.append(watch)
        self._report()

    def _report(self) -> None:
        print("\n=== Production report ===")
        stations: list[Station] = [
            *self.makers.values(),
            *self.qcs.values(),
            self.assembly,
            self.timekeeping,
            self.final_qc,
            self.packaging,
        ]
        for station in stations:
            print(
                f"{station.name:<18} processed={station.processed:<4} "
                f"rejected={station.rejected}"
            )
        print(f"\nShipped watches: {len(self.shipped)}")


if __name__ == "__main__":
    random.seed(42)
    ProductionLine().run(target=5)
