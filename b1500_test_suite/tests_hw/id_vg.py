"""
Id-Vg (Transfer Characteristic) test — Phase 2.

Sweeps gate voltage while holding drain at fixed bias values.
Produces the classic Id-Vg transfer curves used to extract threshold
voltage, subthreshold swing, and on/off ratio.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

from b1500_test_suite.core.config import IdVgConfig
from b1500_test_suite.core.data_manager import DataManager
from b1500_test_suite.core.grid import ChipGrid
from b1500_test_suite.instruments.b1500a import B1500A
from b1500_test_suite.instruments.prober import Prober
from b1500_test_suite.tests_hw.base_test import BaseTest, EventCallback

logger = logging.getLogger(__name__)


class IdVgTest(BaseTest):
    """Gate voltage sweep at multiple drain biases."""

    def __init__(
        self,
        b1500: B1500A,
        prober: Prober,
        data_manager: DataManager,
        grid: ChipGrid,
        config: IdVgConfig,
        event_callback: EventCallback | None = None,
    ):
        super().__init__(b1500, prober, data_manager, grid, config, event_callback)

    @property
    def name(self) -> str:
        return "Id-Vg"

    def run_on_device(self, row: int, col: int) -> dict[str, Any]:
        """Run Id-Vg sweeps at all configured drain voltages."""
        cfg: IdVgConfig = self._config
        all_traces = []

        for vd in cfg.vd_values:
            logger.info("  Id-Vg sweep: Vd=%.3f V on device (%d, %d)", vd, row, col)

            result = self._b1500.run_vg_sweep(
                gate_channel=cfg.gate_channel,
                drain_channel=cfg.drain_channel,
                vg_start=cfg.vg_start,
                vg_stop=cfg.vg_stop,
                vg_steps=cfg.vg_steps,
                vd_bias=vd,
                compliance=cfg.compliance_a,
            )

            self._dm.save_iv_csv(
                f"id_vg_Vd{vd:.3f}",
                result.voltages,
                result.currents_force,
                device_row=row,
                device_col=col,
                extra_headers=["Id_A"],
                extra_columns=[result.currents_sense],
            )

            trace_info = {
                "vd": vd,
                "num_points": result.num_points,
                "vg": result.voltages.tolist(),
                "id": result.currents_sense.tolist(),
            }
            all_traces.append(trace_info)

            self.emit_event("id_vg_trace", {
                "row": row, "col": col, "vd": vd,
                "vg": result.voltages.tolist(),
                "id": result.currents_sense.tolist(),
            })

        if self._dm._plot_dir and len(all_traces) > 0:
            first = all_traces[0]
            extra = [
                (np.array(t["vg"]), np.abs(np.array(t["id"])), f"Vd={t['vd']:.2f} V")
                for t in all_traces[1:]
            ]
            self._dm.generate_plot(
                x=np.array(first["vg"]),
                y=np.abs(np.array(first["id"])),
                xlabel="Gate Voltage (V)",
                ylabel="|Drain Current| (A)",
                title=f"Id-Vg Device ({row},{col})",
                filename="id_vg.png",
                device_row=row,
                device_col=col,
                log_y=True,
                extra_traces=extra,
            )

        return {"traces": len(all_traces), "vd_values": cfg.vd_values}
