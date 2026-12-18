"""
Production-line simulation for configurable analog-watch work orders.
"""

from __future__ import annotations

import random
import time
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Deque, Optional

from work_orders import BASE_DEFECT_RATE, COMPONENT_NAMES, DEFAULT_PARTS


class Quality(Enum):
    OK = auto()
    DEFECTIVE = auto()


class WatchType(Enum):
    ANALOG = "Analog"
    AUTOMATIC = "Automatic"
    CHRONOMETER = "Chronometer"


@dataclass
class Component:
    name: str
    serial: int
    quality: Quality = Quality.OK
    variant: str = ""
    machine: str = ""
    timestamp: float = field(default_factory=time.time)


@dataclass
class Watch:
    serial: int
    components: dict[str, Component] = field(default_factory=dict)
    quality: Quality = Quality.OK
    packaged: bool = False
    calibrated: bool = False
    watch_type: WatchType = WatchType.ANALOG
    order_number: int = 0
    order_name: str = ""
    timestamp: float = field(default_factory=time.time)

    def is_complete(self) -> bool:
        return all(self.components.get(name) for name in COMPONENT_NAMES)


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
        print(f"[{self.name:<20}] {message}")


class ComponentMaker(Station):
    def __init__(
        self,
        component_name: str,
        defect_rate: float = 0.05,
        variant: str = "",
        machine_id: str = "",
    ):
        super().__init__(name=f"Make {component_name}", defect_rate=defect_rate)
        self.component_name = component_name
        self.variant = variant
        self.machine_id = machine_id or f"MKR-{component_name.upper()}-1"
        self._counter = 0

    def process(self, _ignored=None) -> Component:
        self._counter += 1
        self.processed += 1
        component = Component(
            name=self.component_name,
            serial=self._counter,
            quality=self._maybe_defect(),
            variant=self.variant,
            machine=self.machine_id,
            timestamp=time.time(),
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

    def process(
        self,
        components: dict[str, Component],
        watch_type: WatchType = WatchType.ANALOG,
        order_number: int = 0,
        order_name: str = "",
    ) -> Watch:
        self._counter += 1
        self.processed += 1
        watch = Watch(
            serial=self._counter,
            components=components,
            quality=self._maybe_defect(),
            watch_type=watch_type,
            order_number=order_number,
            order_name=order_name or watch_type.value,
            timestamp=time.time(),
        )
        self.log(
            f"assembled {watch.order_name} #{watch.serial} "
            f"-> {watch.quality.name}"
        )
        return watch


class TimekeepingTest(Station):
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
        if (
            not watch.is_complete()
            or watch.quality is Quality.DEFECTIVE
            or not watch.calibrated
        ):
            self.rejected += 1
            self.log(f"REJECT Watch#{watch.serial}")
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
    COMPONENT_NAMES = COMPONENT_NAMES

    def __init__(
        self,
        watch_type: WatchType = WatchType.ANALOG,
        order_number: int = 0,
        order_name: str = "",
        part_variants: Optional[dict[str, str]] = None,
        defect_multipliers: Optional[dict[str, float]] = None,
    ):
        self.watch_type = watch_type
        self.order_number = order_number
        self.order_name = order_name or watch_type.value
        variants = part_variants or DEFAULT_PARTS
        multipliers = defect_multipliers or {}

        self.makers: dict[str, ComponentMaker] = {
            name: ComponentMaker(
                name,
                defect_rate=BASE_DEFECT_RATE[name] * multipliers.get(name, 1.0),
                variant=variants.get(name, ""),
                machine_id=f"MKR-{name.upper()}-{order_number or 1}",
            )
            for name in self.COMPONENT_NAMES
        }
        self.qcs: dict[str, QualityControl] = {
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
        components = {
            name: self.bins[name].popleft() for name in self.COMPONENT_NAMES
        }
        watch = self.assembly.process(
            components, self.watch_type, self.order_number, self.order_name,
        )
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
        print(f"\n=== {self.order_name}: target = {target} watches ===\n")
        while len(self.shipped) < target:
            self._refill_bins()
            watch = self._assemble_one()
            if watch is not None:
                self.shipped.append(watch)
        self._report()

    def _report(self) -> None:
        print(f"\n=== {self.order_name} — Production Report ===")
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
                f"  {station.name:<20} processed={station.processed:<4} "
                f"rejected={station.rejected}"
            )
        print(f"\n  Boxed: {len(self.shipped)}")


if __name__ == "__main__":
    random.seed(42)
    ProductionLine().run(target=5)
