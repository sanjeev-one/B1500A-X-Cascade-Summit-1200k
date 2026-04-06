"""
Base class for all hardware tests.

Defines the interface that every test must implement, and provides
shared utilities for instrument access, data saving, and event emission.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any, Callable

from b1500_test_suite.instruments.b1500a import B1500A
from b1500_test_suite.instruments.prober import Prober
from b1500_test_suite.core.data_manager import DataManager
from b1500_test_suite.core.grid import ChipGrid

logger = logging.getLogger(__name__)

EventCallback = Callable[[str, dict[str, Any]], None]


class BaseTest(ABC):
    """
    Abstract base class for all measurement tests.

    Subclasses must implement:
      - name: human-readable test name
      - run_on_device(): execute the test on a single device
    """

    def __init__(
        self,
        b1500: B1500A,
        prober: Prober,
        data_manager: DataManager,
        grid: ChipGrid,
        config: Any,
        event_callback: EventCallback | None = None,
    ):
        self._b1500 = b1500
        self._prober = prober
        self._dm = data_manager
        self._grid = grid
        self._config = config
        self._event_cb = event_callback

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable name of this test."""
        ...

    @abstractmethod
    def run_on_device(self, row: int, col: int) -> dict[str, Any]:
        """
        Run this test on a single device at (row, col).
        Returns a dict of results/metadata.
        """
        ...

    def emit_event(self, event_type: str, data: dict[str, Any]) -> None:
        """Send a real-time event to the web dashboard (if callback registered)."""
        if self._event_cb is not None:
            self._event_cb(event_type, data)

    def run_on_working_devices(self, pitch_x: float, pitch_y: float) -> list[dict[str, Any]]:
        """
        Run this test on all working devices in serpentine order.
        Moves the prober automatically between devices.
        """
        results = []
        working = list(self._grid.working_devices_serpentine())
        total = len(working)

        logger.info("=== Starting %s on %d working devices ===", self.name, total)
        self.emit_event("test_start", {"test": self.name, "total_devices": total})

        for idx, (row, col) in enumerate(working):
            logger.info("[%s] Device (%d, %d) — %d/%d", self.name, row, col, idx + 1, total)
            self.emit_event("test_device_start", {
                "test": self.name, "row": row, "col": col,
                "progress": idx + 1, "total": total,
            })

            self._prober.move_to_device(row, col, pitch_x, pitch_y)

            try:
                result = self.run_on_device(row, col)
                result["row"] = row
                result["col"] = col
                result["success"] = True
                results.append(result)
                self.emit_event("test_device_complete", {
                    "test": self.name, "row": row, "col": col,
                    "result": result,
                })
            except Exception as e:
                logger.error("[%s] Device (%d, %d) FAILED: %s", self.name, row, col, e)
                results.append({"row": row, "col": col, "success": False, "error": str(e)})
                self.emit_event("test_device_error", {
                    "test": self.name, "row": row, "col": col, "error": str(e),
                })

        logger.info("=== %s complete: %d/%d succeeded ===",
                     self.name, sum(1 for r in results if r.get("success")), total)
        self.emit_event("test_complete", {"test": self.name, "results_count": len(results)})
        return results
