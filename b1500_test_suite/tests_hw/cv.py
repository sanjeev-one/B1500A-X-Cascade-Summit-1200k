"""
CV (Capacitance-Voltage) test — Phase 4.

Sweeps DC bias on the CMU while measuring capacitance and conductance.
Used to extract oxide thickness, doping concentration, and interface
trap density.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

from b1500_test_suite.core.config import CVConfig
from b1500_test_suite.core.data_manager import DataManager
from b1500_test_suite.core.grid import ChipGrid
from b1500_test_suite.instruments.b1500a import B1500A
from b1500_test_suite.instruments.prober import Prober
from b1500_test_suite.tests_hw.base_test import BaseTest, EventCallback

logger = logging.getLogger(__name__)


class CVTest(BaseTest):
    """Capacitance-Voltage measurement using the CMU."""

    def __init__(
        self,
        b1500: B1500A,
        prober: Prober,
        data_manager: DataManager,
        grid: ChipGrid,
        config: CVConfig,
        event_callback: EventCallback | None = None,
    ):
        super().__init__(b1500, prober, data_manager, grid, config, event_callback)

    @property
    def name(self) -> str:
        return "CV"

    def run_on_device(self, row: int, col: int) -> dict[str, Any]:
        """Run a CV sweep on a single device."""
        cfg: CVConfig = self._config

        logger.info("  CV sweep: DC %.2f→%.2f V, AC %.0f Hz on device (%d, %d)",
                     cfg.dc_bias_start_v, cfg.dc_bias_stop_v, cfg.ac_frequency_hz, row, col)

        result = self._b1500.run_cv_sweep(
            cmu_channel=cfg.cmu_channel,
            dc_start=cfg.dc_bias_start_v,
            dc_stop=cfg.dc_bias_stop_v,
            dc_steps=cfg.dc_bias_steps,
            ac_freq_hz=cfg.ac_frequency_hz,
            ac_amplitude_v=cfg.ac_amplitude_v,
        )

        self._dm.save_cv_csv(
            dc_bias=result.dc_bias,
            capacitance=result.capacitance,
            conductance=result.conductance,
            device_row=row,
            device_col=col,
        )

        if self._dm._plot_dir:
            self._dm.generate_plot(
                x=result.dc_bias,
                y=result.capacitance,
                xlabel="DC Bias (V)",
                ylabel="Capacitance (F)",
                title=f"C-V Device ({row},{col})",
                filename="cv.png",
                device_row=row,
                device_col=col,
            )

        self.emit_event("cv_result", {
            "row": row, "col": col,
            "dc_bias": result.dc_bias.tolist(),
            "capacitance": result.capacitance.tolist(),
            "conductance": result.conductance.tolist(),
        })

        return {
            "num_points": result.num_points,
            "max_capacitance": float(np.max(result.capacitance)) if result.num_points > 0 else None,
        }
