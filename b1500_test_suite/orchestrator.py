"""
Test Suite Orchestrator.

Manages the full test flow:
  1. Chip Scan — identify working devices
  2. Id-Vg    — transfer characteristics on working devices
  3. Id Recovery — stress-recovery on working devices
  4. CV       — capacitance-voltage on working devices

The order is intentional: scanning first avoids wasting time on dead
devices. Id-Vg is non-destructive and quick. Id Recovery applies stress
that could shift device behavior, so it runs before CV (which requires
accurate capacitance from a clean device). CV runs last since it uses
the CMU rather than SMUs.

Future extension point: temperature sweeps. The orchestrator can be
wrapped in a temperature loop that changes the chuck temperature and
re-runs the full sequence (or a subset) at each setpoint.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

from b1500_test_suite.core.config import TestSuiteConfig
from b1500_test_suite.core.data_manager import DataManager
from b1500_test_suite.core.grid import ChipGrid
from b1500_test_suite.instruments.b1500a import B1500A, VisaResourceManager
from b1500_test_suite.instruments.prober import Prober
from b1500_test_suite.tests_hw.chip_scan import ChipScanTest
from b1500_test_suite.tests_hw.id_vg import IdVgTest
from b1500_test_suite.tests_hw.id_recovery import IdRecoveryTest
from b1500_test_suite.tests_hw.cv import CVTest

logger = logging.getLogger(__name__)

EventCallback = Callable[[str, dict[str, Any]], None]


class RunPhase(Enum):
    IDLE = "idle"
    CHIP_SCAN = "chip_scan"
    ID_VG = "id_vg"
    ID_RECOVERY = "id_recovery"
    CV = "cv"
    COMPLETE = "complete"
    ERROR = "error"


@dataclass
class RunState:
    """Tracks the current state of the test run for the dashboard."""
    phase: RunPhase = RunPhase.IDLE
    started_at: float | None = None
    finished_at: float | None = None
    current_device: tuple[int, int] | None = None
    progress: int = 0
    total_devices: int = 0
    chip_scan_summary: dict | None = None
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        elapsed = 0.0
        if self.started_at:
            end = self.finished_at or time.time()
            elapsed = end - self.started_at
        return {
            "phase": self.phase.value,
            "elapsed_s": round(elapsed, 1),
            "current_device": self.current_device,
            "progress": self.progress,
            "total_devices": self.total_devices,
            "chip_scan_summary": self.chip_scan_summary,
            "errors": self.errors[-20:],
        }


class Orchestrator:
    """
    Coordinates the full test sequence.

    Can be used standalone (CLI) or driven by the web app.
    """

    def __init__(
        self,
        config: TestSuiteConfig,
        resource_manager: VisaResourceManager | None = None,
        event_callback: EventCallback | None = None,
    ):
        self._config = config
        self._rm = resource_manager
        self._event_cb = event_callback
        self._state = RunState()

        self._grid = ChipGrid(config.grid.rows, config.grid.cols)
        self._dm = DataManager(config.output.data_dir, config.output.plot_dir)

        self._b1500: B1500A | None = None
        self._prober: Prober | None = None

    @property
    def state(self) -> RunState:
        return self._state

    @property
    def grid(self) -> ChipGrid:
        return self._grid

    @property
    def data_manager(self) -> DataManager:
        return self._dm

    def _emit(self, event: str, data: dict[str, Any]) -> None:
        if self._event_cb:
            self._event_cb(event, {**data, "state": self._state.to_dict()})

    # -- instrument lifecycle ------------------------------------------------

    def connect_instruments(self) -> None:
        if self._rm is None:
            import pyvisa
            self._rm = pyvisa.ResourceManager()

        cfg = self._config.instruments
        self._b1500 = B1500A(
            self._rm, cfg.b1500a_address,
            cfg.b1500a_timeout_ms, cfg.b1500a_sweep_timeout_ms,
        )
        self._prober = Prober(
            self._rm, cfg.prober_address,
            cfg.prober_timeout_ms, cfg.prober_delay_s,
        )

        self._b1500.connect()
        self._prober.connect()
        logger.info("All instruments connected")
        self._emit("instruments_connected", {})

    def disconnect_instruments(self) -> None:
        if self._b1500:
            self._b1500.disconnect()
        if self._prober:
            self._prober.disconnect()
        logger.info("All instruments disconnected")

    # -- test execution ------------------------------------------------------

    def run(self) -> dict[str, Any]:
        """
        Execute the full test sequence.
        Returns a summary dict of all results.
        """
        self._state = RunState(started_at=time.time())
        results: dict[str, Any] = {}

        try:
            self.connect_instruments()
            assert self._b1500 is not None
            assert self._prober is not None

            cfg = self._config
            pitch_x = cfg.grid.pitch_x_um
            pitch_y = cfg.grid.pitch_y_um

            # Phase 1: Chip Scan
            if cfg.tests.chip_scan.enabled:
                self._state.phase = RunPhase.CHIP_SCAN
                self._emit("phase_start", {"phase": "chip_scan"})

                scan = ChipScanTest(
                    self._b1500, self._prober, self._dm, self._grid,
                    cfg.tests.chip_scan,
                    cfg.instruments.force_channel,
                    cfg.instruments.sense_channel,
                    event_callback=self._event_cb,
                )
                scan_results = scan.run_full_scan(pitch_x, pitch_y)
                results["chip_scan"] = scan_results
                self._state.chip_scan_summary = scan_results

                self._emit("phase_complete", {"phase": "chip_scan", "summary": scan_results})

            working_count = self._grid.num_working
            if working_count == 0:
                logger.warning("No working devices found — skipping remaining tests")
                self._state.phase = RunPhase.COMPLETE
                self._state.finished_at = time.time()
                results["skipped"] = "No working devices"
                return results

            # Return to origin before starting test phases
            self._prober.return_to_origin(pitch_x, pitch_y)

            # Phase 2: Id-Vg
            if cfg.tests.id_vg.enabled:
                self._state.phase = RunPhase.ID_VG
                self._emit("phase_start", {"phase": "id_vg"})

                id_vg = IdVgTest(
                    self._b1500, self._prober, self._dm, self._grid,
                    cfg.tests.id_vg,
                    event_callback=self._event_cb,
                )
                results["id_vg"] = id_vg.run_on_working_devices(pitch_x, pitch_y)
                self._prober.return_to_origin(pitch_x, pitch_y)

                self._emit("phase_complete", {"phase": "id_vg"})

            # Phase 3: Id Recovery
            if cfg.tests.id_recovery.enabled:
                self._state.phase = RunPhase.ID_RECOVERY
                self._emit("phase_start", {"phase": "id_recovery"})

                recovery = IdRecoveryTest(
                    self._b1500, self._prober, self._dm, self._grid,
                    cfg.tests.id_recovery,
                    event_callback=self._event_cb,
                )
                results["id_recovery"] = recovery.run_on_working_devices(pitch_x, pitch_y)
                self._prober.return_to_origin(pitch_x, pitch_y)

                self._emit("phase_complete", {"phase": "id_recovery"})

            # Phase 4: CV
            if cfg.tests.cv.enabled:
                self._state.phase = RunPhase.CV
                self._emit("phase_start", {"phase": "cv"})

                cv = CVTest(
                    self._b1500, self._prober, self._dm, self._grid,
                    cfg.tests.cv,
                    event_callback=self._event_cb,
                )
                results["cv"] = cv.run_on_working_devices(pitch_x, pitch_y)
                self._prober.return_to_origin(pitch_x, pitch_y)

                self._emit("phase_complete", {"phase": "cv"})

            self._state.phase = RunPhase.COMPLETE
            self._state.finished_at = time.time()
            logger.info("Full test suite completed successfully")
            self._emit("run_complete", {"results": "success"})

        except Exception as e:
            self._state.phase = RunPhase.ERROR
            self._state.errors.append(str(e))
            self._state.finished_at = time.time()
            logger.exception("Test suite failed: %s", e)
            self._emit("run_error", {"error": str(e)})
            results["error"] = str(e)

        finally:
            self.disconnect_instruments()

        return results
