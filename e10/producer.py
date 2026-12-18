"""
Generate simulated analog-watch line telemetry and send it to InfluxDB.

The watch Docker service runs this producer. Values represent a simulated
assembly, quality, and timekeeping-calibration line.
"""

from __future__ import annotations

import logging
import os
import random
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone


LOGGER = logging.getLogger("watch-producer")
COMPONENT_YIELDS = (0.95, 0.96, 0.94, 0.95, 0.97, 0.95)
ASSEMBLY_YIELD = 0.98
CALIBRATION_YIELD = 0.96
CALIBRATION_SETPOINT_C = 23.0
CALIBRATION_ERROR_LIMIT_MS_PER_DAY = 10.0
LINE_STATE_CODES = {"Fault": 0, "Standby": 1, "Productive": 2}


@dataclass
class WatchLineSimulator:
    """Deterministic-per-seed state machine for the watch telemetry stream."""

    rng: random.Random = field(default_factory=random.Random)
    boxed_watches: int = 0
    rejected_watches: int = 0
    fault_count: int = 0
    speed_multiplier: float = 1.0
    calibration_temperature_c: float = CALIBRATION_SETPOINT_C
    cycle_elapsed: float = 0.0
    fault_ticks_remaining: int = 0
    ticks: int = 0
    boxed_times: deque[float] = field(default_factory=deque)

    def sample(self, now: float | None = None) -> dict[str, int | float | str]:
        """Advance the simulated line one second and return one telemetry row."""
        now = time.time() if now is None else now
        self.ticks += 1

        self.calibration_temperature_c += (
            (CALIBRATION_SETPOINT_C - self.calibration_temperature_c) * 0.08
            + self.rng.uniform(-0.18, 0.18)
        )
        if self.ticks % 20 == 0:
            self.speed_multiplier = self.rng.choice((1.0, 1.5, 2.0, 2.5, 3.0))

        if self.fault_ticks_remaining:
            self.fault_ticks_remaining -= 1
            state = "Fault"
        elif self.rng.random() < 0.003:
            self.fault_ticks_remaining = self.rng.randint(8, 20)
            self.fault_count += 1
            state = "Fault"
        else:
            state = self.rng.choices(
                ("Productive", "Standby"), weights=(0.9, 0.1), k=1,
            )[0]

        calibration_error = self.rng.gauss(0.0, 2.2)
        if state == "Productive":
            self.cycle_elapsed += self.speed_multiplier
            if self.cycle_elapsed >= 12.0:
                self.cycle_elapsed -= 12.0
                parts_pass = all(
                    self.rng.random() < yield_rate
                    for yield_rate in COMPONENT_YIELDS
                )
                watch_pass = (
                    parts_pass
                    and self.rng.random() < ASSEMBLY_YIELD
                    and self.rng.random() < CALIBRATION_YIELD
                    and abs(calibration_error) <= CALIBRATION_ERROR_LIMIT_MS_PER_DAY
                )
                if watch_pass:
                    self.boxed_watches += 1
                    self.boxed_times.append(now)
                else:
                    self.rejected_watches += 1

        while self.boxed_times and self.boxed_times[0] < now - 60.0:
            self.boxed_times.popleft()

        inspected = self.boxed_watches + self.rejected_watches
        yield_pct = (
            self.boxed_watches / inspected * 100.0 if inspected else 100.0
        )
        calibration_temp_fault = not (
            18.0 <= self.calibration_temperature_c <= 28.0
        )
        if calibration_temp_fault:
            state = "Fault"

        return {
            "boxed_watches": self.boxed_watches,
            "rejected_watches": self.rejected_watches,
            "first_pass_yield_pct": yield_pct,
            "production_rate_per_minute": len(self.boxed_times),
            "line_speed_multiplier": self.speed_multiplier,
            "timekeeping_error_ms_per_day": calibration_error,
            "calibration_temp_c": self.calibration_temperature_c,
            "line_state_code": LINE_STATE_CODES[state],
            "fault_count": self.fault_count,
            "line_state": state,
        }


def main() -> None:
    from influxdb_client import InfluxDBClient, Point
    from influxdb_client.client.write_api import SYNCHRONOUS

    url = os.environ.get("INFLUX_URL", "http://localhost:8086")
    token = os.environ["INFLUX_TOKEN"]
    org = os.environ.get("INFLUX_ORG", "watch-line")
    bucket = os.environ.get("INFLUX_BUCKET", "watch-production")
    line_id = os.environ.get("WATCH_LINE_ID", "WATCH-01")
    interval = float(os.environ.get("SAMPLE_INTERVAL", "1"))
    if interval <= 0:
        raise ValueError("SAMPLE_INTERVAL must be greater than zero")

    simulator = WatchLineSimulator()
    LOGGER.info(
        "Streaming simulated watch-line data to %s (bucket=%s, line=%s)",
        url, bucket, line_id,
    )
    with InfluxDBClient(url=url, token=token, org=org) as client:
        write_api = client.write_api(write_options=SYNCHRONOUS)
        while True:
            sample = simulator.sample()
            point = Point("watch_line").tag("line", line_id)
            for name in (
                "boxed_watches",
                "rejected_watches",
                "first_pass_yield_pct",
                "production_rate_per_minute",
                "line_speed_multiplier",
                "timekeeping_error_ms_per_day",
                "calibration_temp_c",
                "line_state_code",
                "fault_count",
            ):
                point = point.field(name, sample[name])
            point = point.field("line_state", sample["line_state"])
            point = point.time(datetime.now(timezone.utc))
            write_api.write(bucket=bucket, org=org, record=point)
            LOGGER.info(
                "state=%s boxed=%d rejected=%d yield=%.1f%% speed=%.1fx",
                sample["line_state"], sample["boxed_watches"],
                sample["rejected_watches"], sample["first_pass_yield_pct"],
                sample["line_speed_multiplier"],
            )
            time.sleep(interval)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    main()
