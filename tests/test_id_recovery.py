"""Tests for the Id Recovery test module."""

import numpy as np
import pytest
from unittest.mock import MagicMock

from b1500_test_suite.core.config import IdRecoveryConfig
from b1500_test_suite.core.grid import ChipGrid, DeviceStatus
from b1500_test_suite.instruments.b1500a import B1500A, SweepResult
from b1500_test_suite.instruments.prober import Prober
from b1500_test_suite.tests_hw.id_recovery import IdRecoveryTest


@pytest.fixture
def recovery_config():
    return IdRecoveryConfig(
        enabled=True,
        stress_voltage_v=3.0,
        stress_duration_s=0.001,
        recovery_vg_start=-1.0,
        recovery_vg_stop=1.0,
        recovery_vg_steps=11,
        vd_bias_v=0.05,
        compliance_a=0.01,
        num_cycles=2,
        delay_between_cycles_s=0.001,
        gate_channel=2,
        drain_channel=3,
    )


@pytest.fixture
def recovery_test(data_manager, small_grid, recovery_config):
    b1500 = MagicMock(spec=B1500A)
    prober = MagicMock(spec=Prober)

    vg = np.linspace(-1, 1, 11)
    id_vals = 1e-6 * np.exp(vg)
    b1500.run_vg_sweep.return_value = SweepResult(
        voltages=vg, currents_force=id_vals, currents_sense=id_vals * 0.95,
    )
    b1500.apply_dc_stress = MagicMock()

    return IdRecoveryTest(b1500, prober, data_manager, small_grid, recovery_config)


class TestIdRecovery:
    def test_name(self, recovery_test):
        assert recovery_test.name == "Id Recovery"

    def test_run_on_device(self, recovery_test):
        result = recovery_test.run_on_device(0, 0)
        assert result["num_cycles"] == 2
        # baseline + 2 cycles = 3 total sweeps
        assert result["cycles"] == 3

    def test_stress_applied(self, recovery_test):
        recovery_test.run_on_device(0, 0)
        assert recovery_test._b1500.apply_dc_stress.call_count == 2

    def test_sweep_count(self, recovery_test):
        recovery_test.run_on_device(0, 0)
        # 1 baseline + 2 recovery = 3
        assert recovery_test._b1500.run_vg_sweep.call_count == 3

    def test_csv_saved(self, recovery_test, data_manager):
        recovery_test.run_on_device(0, 0)
        csvs = list(data_manager.run_dir.glob("*.csv"))
        assert len(csvs) >= 3  # baseline + 2 cycles

    def test_plot_saved(self, recovery_test, data_manager):
        recovery_test.run_on_device(0, 0)
        plots = list(data_manager.plot_dir.glob("*.png"))
        assert len(plots) >= 1

    def test_run_on_working_devices(self, recovery_test, small_grid):
        small_grid.set_status(0, 0, DeviceStatus.WORKING)
        results = recovery_test.run_on_working_devices(500, 500)
        assert len(results) == 1
        assert results[0]["success"] is True
