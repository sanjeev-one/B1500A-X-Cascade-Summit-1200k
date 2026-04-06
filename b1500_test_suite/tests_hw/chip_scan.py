"""
Chip Scan test — Phase 1.

Performs a quick IV contact check on every device in the grid
to identify which devices have good probe contact. This must run
first so subsequent tests can skip dead/missing devices.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

from b1500_test_suite.core.config import ChipScanConfig
from b1500_test_suite.core.data_manager import DataManager
from b1500_test_suite.core.grid import ChipGrid, DeviceStatus
from b1500_test_suite.instruments.b1500a import B1500A
from b1500_test_suite.instruments.prober import Prober
from b1500_test_suite.tests_hw.base_test import BaseTest, EventCallback

logger = logging.getLogger(__name__)


class ChipScanTest(BaseTest):
    """Quick contact check across the entire chip grid."""

    def __init__(
        self,
        b1500: B1500A,
        prober: Prober,
        data_manager: DataManager,
        grid: ChipGrid,
        config: ChipScanConfig,
        force_channel: int,
        sense_channel: int,
        event_callback: EventCallback | None = None,
    ):
        super().__init__(b1500, prober, data_manager, grid, config, event_callback)
        self._force_ch = force_channel
        self._sense_ch = sense_channel

    @property
    def name(self) -> str:
        return "Chip Scan"

    def check_contact(self, voltages: np.ndarray, currents: np.ndarray) -> tuple[bool, float | None]:
        """
        Determine if probes are in contact based on the last sweep point.
        Returns (is_connected, resistance_ohm_or_None).
        """
        if len(voltages) == 0 or len(currents) == 0:
            return False, None

        v = voltages[-1]
        i = currents[-1]

        if abs(i) < self._config.contact_threshold_a:
            return False, None

        resistance = abs(v / i) if i != 0 else None
        return True, resistance

    def run_on_device(self, row: int, col: int) -> dict[str, Any]:
        """Run a contact check sweep on a single device."""
        cfg = self._config

        result_data = self._b1500.run_iv_sweep(
            force_channel=self._force_ch,
            sense_channel=self._sense_ch,
            v_start=cfg.sweep_start_v,
            v_stop=cfg.sweep_stop_v,
            steps=cfg.sweep_steps,
            compliance=cfg.compliance_a,
        )

        connected, resistance = self.check_contact(
            result_data.voltages, result_data.currents_force
        )

        if connected:
            self._grid.set_status(row, col, DeviceStatus.WORKING, resistance)
        else:
            self._grid.set_status(row, col, DeviceStatus.FAILED)

        if self._dm._data_dir:
            self._dm.save_iv_csv(
                "chip_scan",
                result_data.voltages,
                result_data.currents_force,
                device_row=row,
                device_col=col,
                extra_headers=["Current_Sense_A"],
                extra_columns=[result_data.currents_sense],
            )

        return {
            "connected": connected,
            "resistance": resistance,
            "num_points": result_data.num_points,
        }

    def run_full_scan(self, pitch_x: float, pitch_y: float) -> dict[str, Any]:
        """
        Scan every device on the chip (not just working ones).
        This is the entry point for Phase 1.
        """
        total = self._grid.total_devices
        logger.info("=" * 60)
        logger.info("CHIP SCAN: Scanning all %d devices on %dx%d grid",
                     total, self._grid.rows, self._grid.cols)
        logger.info("=" * 60)
        self.emit_event("chip_scan_start", {
            "total": total, "rows": self._grid.rows, "cols": self._grid.cols,
        })

        results = []
        for idx, (row, col) in enumerate(self._grid.serpentine_order()):
            logger.info("[Chip Scan] Device (%d, %d) — %d/%d", row, col, idx + 1, total)
            self.emit_event("chip_scan_device", {
                "row": row, "col": col, "progress": idx + 1, "total": total,
            })

            self._prober.move_to_device(row, col, pitch_x, pitch_y)

            try:
                result = self.run_on_device(row, col)
                result["row"] = row
                result["col"] = col
                results.append(result)

                status_str = "WORKING" if result["connected"] else "FAILED"
                r_str = f" R={result['resistance']:.2f} Ω" if result["resistance"] else ""
                logger.info("  -> %s%s", status_str, r_str)

                self.emit_event("chip_scan_result", {
                    "row": row, "col": col,
                    "status": status_str.lower(),
                    "resistance": result["resistance"],
                })
            except Exception as e:
                logger.error("  -> ERROR: %s", e)
                self._grid.set_status(row, col, DeviceStatus.FAILED)
                results.append({"row": row, "col": col, "connected": False, "error": str(e)})

        working = self._grid.num_working
        failed = self._grid.num_failed
        logger.info("=" * 60)
        logger.info("CHIP SCAN COMPLETE: %d working, %d failed out of %d total",
                     working, failed, total)
        logger.info("Yield: %.1f%%", 100.0 * working / total if total > 0 else 0)
        logger.info("=" * 60)

        self._dm.save_chip_scan_summary(self._grid.to_dict())

        summary = {
            "total": total,
            "working": working,
            "failed": failed,
            "yield_pct": 100.0 * working / total if total > 0 else 0,
            "devices": results,
        }

        self.emit_event("chip_scan_complete", summary)
        return summary
