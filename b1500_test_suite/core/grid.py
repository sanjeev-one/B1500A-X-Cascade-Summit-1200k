"""
Chip grid model.

Tracks which devices on the chip have been scanned, which are working,
and provides an efficient traversal order (serpentine / boustrophedon)
to minimize probe travel.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Iterator

logger = logging.getLogger(__name__)


class DeviceStatus(Enum):
    UNTESTED = "untested"
    WORKING = "working"
    FAILED = "failed"


@dataclass
class DeviceInfo:
    row: int
    col: int
    status: DeviceStatus = DeviceStatus.UNTESTED
    resistance: float | None = None
    metadata: dict = field(default_factory=dict)


class ChipGrid:
    """
    Manages a 2D grid of devices on the chip.
    Provides traversal orders and status tracking.
    """

    def __init__(self, rows: int, cols: int):
        self._rows = rows
        self._cols = cols
        self._devices: dict[tuple[int, int], DeviceInfo] = {}
        for r in range(rows):
            for c in range(cols):
                self._devices[(r, c)] = DeviceInfo(row=r, col=c)

    @property
    def rows(self) -> int:
        return self._rows

    @property
    def cols(self) -> int:
        return self._cols

    @property
    def total_devices(self) -> int:
        return self._rows * self._cols

    def get_device(self, row: int, col: int) -> DeviceInfo:
        return self._devices[(row, col)]

    def set_status(self, row: int, col: int, status: DeviceStatus, resistance: float | None = None) -> None:
        dev = self._devices[(row, col)]
        dev.status = status
        if resistance is not None:
            dev.resistance = resistance
        logger.info("Device (%d, %d): %s%s", row, col, status.value,
                     f" R={resistance:.2f} Ω" if resistance else "")

    def get_working_devices(self) -> list[DeviceInfo]:
        return [d for d in self._devices.values() if d.status == DeviceStatus.WORKING]

    def get_failed_devices(self) -> list[DeviceInfo]:
        return [d for d in self._devices.values() if d.status == DeviceStatus.FAILED]

    def get_untested_devices(self) -> list[DeviceInfo]:
        return [d for d in self._devices.values() if d.status == DeviceStatus.UNTESTED]

    @property
    def num_working(self) -> int:
        return len(self.get_working_devices())

    @property
    def num_failed(self) -> int:
        return len(self.get_failed_devices())

    def serpentine_order(self) -> Iterator[tuple[int, int]]:
        """
        Yield (row, col) in serpentine (boustrophedon) order.
        Even rows go left-to-right, odd rows go right-to-left.
        Minimizes total probe travel distance.
        """
        for row in range(self._rows):
            cols = range(self._cols) if row % 2 == 0 else range(self._cols - 1, -1, -1)
            for col in cols:
                yield (row, col)

    def working_devices_serpentine(self) -> Iterator[tuple[int, int]]:
        """Yield only working device coordinates in serpentine order."""
        for row, col in self.serpentine_order():
            if self._devices[(row, col)].status == DeviceStatus.WORKING:
                yield (row, col)

    def to_dict(self) -> dict:
        """Serializable representation for the web dashboard."""
        return {
            "rows": self._rows,
            "cols": self._cols,
            "devices": {
                f"{r},{c}": {
                    "row": d.row,
                    "col": d.col,
                    "status": d.status.value,
                    "resistance": d.resistance,
                }
                for (r, c), d in self._devices.items()
            },
        }
