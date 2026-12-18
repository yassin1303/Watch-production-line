"""
MES state for production orders, line metrics, and watch genealogy.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from prod import Watch
from work_orders import WorkOrder


class LineStatus(Enum):
    IDLE = "LINE IDLE"
    RUNNING = "LINE RUNNING"
    DONE = "ORDER COMPLETE"
    STOPPED = "LINE STOPPED"


@dataclass
class LineData:
    order_number: int = 0
    name: str = ""
    target: int = 0
    produced: int = 0
    rejected: int = 0
    status: LineStatus = LineStatus.IDLE
    parts: dict[str, str] = field(default_factory=dict)

    def yield_pct(self) -> float:
        total = self.produced + self.rejected
        return round(self.produced / total * 100, 1) if total else 0.0

    def target_met(self) -> bool:
        return self.target > 0 and self.produced >= self.target


class MES:
    """Shared state written by production workers and displayed by the HMI."""

    def __init__(self) -> None:
        self.lines: dict[int, LineData] = {}
        self.genealogy: list[Watch] = []

    def configure(self, work_orders: list[WorkOrder]) -> None:
        self.lines = {
            order.order_number: LineData(
                order_number=order.order_number,
                name=order.name,
                target=order.quantity,
                parts=dict(order.parts),
            )
            for order in work_orders
        }

    def set_target(self, order_number: int, target: int) -> None:
        self.lines[order_number].target = target

    def reset_line(self, order_number: int) -> None:
        data = self.lines[order_number]
        data.produced = 0
        data.rejected = 0
        data.status = LineStatus.IDLE

    def record_produced(self, order_number: int) -> bool:
        data = self.lines[order_number]
        data.produced += 1
        if data.target_met():
            data.status = LineStatus.DONE
            return True
        return False

    def record_rejected(self, order_number: int) -> None:
        self.lines[order_number].rejected += 1

    def set_status(self, order_number: int, status: LineStatus) -> None:
        self.lines[order_number].status = status

    def record_genealogy(self, watch: Watch) -> None:
        self.genealogy.append(watch)

    def data(self, order_number: int) -> LineData:
        return self.lines[order_number]
