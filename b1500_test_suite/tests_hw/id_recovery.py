"""
Id Recovery (Stress-Measure) test — Phase 3.

Applies DC stress to the gate, then measures the transfer characteristic
to observe threshold voltage shift and recovery. Repeats over multiple
stress-recovery cycles to track degradation and recovery dynamics.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

from b1500_test_suite.core.config import IdRecoveryConfig
from b1500_test_suite.core.data_manager import DataManager
from b1500_test_suite.core.grid import ChipGrid
from b1500_test_suite.instruments.b1500a import B1500A
from b1500_test_suite.instruments.prober import Prober
from b1500_test_suite.tests_hw.base_test import BaseTest, EventCallback

logger = logging.getLogger(__name__)


class IdRecoveryTest(BaseTest):
    """Stress-measure cycle to characterize threshold voltage recovery."""

    def __init__(
        self,
        b1500: B1500A,
        prober: Prober,
        data_manager: DataManager,
        grid: ChipGrid,
        config: IdRecoveryConfig,
        event_callback: EventCallback | None = None,
    ):
        super().__init__(b1500, prober, data_manager, grid, config, event_callback)

    @property
    def name(self) -> str:
        return "Id Recovery"

    def run_on_device(self, row: int, col: int) -> dict[str, Any]:
        """Run stress-measure cycles on a single device."""
        cfg: IdRecoveryConfig = self._config
        cycles_data = []

        logger.info("  Running %d stress-recovery cycles on device (%d, %d)",
                     cfg.num_cycles, row, col)

        baseline = self._b1500.run_vg_sweep(
            gate_channel=cfg.gate_channel,
            drain_channel=cfg.drain_channel,
            vg_start=cfg.recovery_vg_start,
            vg_stop=cfg.recovery_vg_stop,
            vg_steps=cfg.recovery_vg_steps,
            vd_bias=cfg.vd_bias_v,
            compliance=cfg.compliance_a,
        )

        self._dm.save_iv_csv(
            "id_recovery_baseline",
            baseline.voltages,
            baseline.currents_sense,
            device_row=row,
            device_col=col,
        )

        baseline_data = {
            "cycle": 0,
            "phase": "baseline",
            "vg": baseline.voltages.tolist(),
            "id": baseline.currents_sense.tolist(),
        }
        cycles_data.append(baseline_data)

        self.emit_event("id_recovery_baseline", {
            "row": row, "col": col,
            "vg": baseline.voltages.tolist(),
            "id": baseline.currents_sense.tolist(),
        })

        for cycle in range(1, cfg.num_cycles + 1):
            logger.info("  Cycle %d/%d: Stressing at %.2f V for %.1f s",
                         cycle, cfg.num_cycles, cfg.stress_voltage_v, cfg.stress_duration_s)

            self.emit_event("id_recovery_stress", {
                "row": row, "col": col, "cycle": cycle,
                "voltage": cfg.stress_voltage_v, "duration": cfg.stress_duration_s,
            })

            self._b1500.apply_dc_stress(
                channel=cfg.gate_channel,
                voltage=cfg.stress_voltage_v,
                duration_s=cfg.stress_duration_s,
                compliance=cfg.compliance_a,
            )

            logger.info("  Cycle %d/%d: Measuring recovery Id-Vg", cycle, cfg.num_cycles)

            recovery = self._b1500.run_vg_sweep(
                gate_channel=cfg.gate_channel,
                drain_channel=cfg.drain_channel,
                vg_start=cfg.recovery_vg_start,
                vg_stop=cfg.recovery_vg_stop,
                vg_steps=cfg.recovery_vg_steps,
                vd_bias=cfg.vd_bias_v,
                compliance=cfg.compliance_a,
            )

            self._dm.save_iv_csv(
                f"id_recovery_cycle{cycle}",
                recovery.voltages,
                recovery.currents_sense,
                device_row=row,
                device_col=col,
            )

            cycle_data = {
                "cycle": cycle,
                "phase": "recovery",
                "vg": recovery.voltages.tolist(),
                "id": recovery.currents_sense.tolist(),
            }
            cycles_data.append(cycle_data)

            self.emit_event("id_recovery_trace", {
                "row": row, "col": col, "cycle": cycle,
                "vg": recovery.voltages.tolist(),
                "id": recovery.currents_sense.tolist(),
            })

            if cycle < cfg.num_cycles:
                import time
                logger.info("  Waiting %.1f s before next cycle", cfg.delay_between_cycles_s)
                time.sleep(cfg.delay_between_cycles_s)

        if self._dm._plot_dir:
            bl = cycles_data[0]
            extra = [
                (np.array(cd["vg"]), np.abs(np.array(cd["id"])),
                 f"Cycle {cd['cycle']}")
                for cd in cycles_data[1:]
            ]
            self._dm.generate_plot(
                x=np.array(bl["vg"]),
                y=np.abs(np.array(bl["id"])),
                xlabel="Gate Voltage (V)",
                ylabel="|Drain Current| (A)",
                title=f"Id Recovery Device ({row},{col})",
                filename="id_recovery.png",
                device_row=row,
                device_col=col,
                log_y=True,
                extra_traces=extra,
            )

        return {"num_cycles": cfg.num_cycles, "cycles": len(cycles_data)}
