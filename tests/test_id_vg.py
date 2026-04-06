"""Tests for the Id-Vg test module."""

import numpy as np
import pytest
from unittest.mock import MagicMock

from b1500_test_suite.core.config import IdVgConfig
from b1500_test_suite.core.grid import ChipGrid, DeviceStatus
from b1500_test_suite.instruments.b1500a import B1500A, SweepResult
from b1500_test_suite.instruments.prober import Prober
from b1500_test_suite.tests_hw.id_vg import IdVgTest


@pytest.fixture
def id_vg_config():
    return IdVgConfig(
        enabled=True,
        vg_start=-2.0,
        vg_stop=2.0,
        vg_steps=11,
        vd_values=[0.05, 0.5],
        compliance_a=0.01,
        gate_channel=2,
        drain_channel=3,
    )


@pytest.fixture
def id_vg_test(data_manager, small_grid, id_vg_config):
    b1500 = MagicMock(spec=B1500A)
    prober = MagicMock(spec=Prober)

    vg = np.linspace(-2, 2, 11)
    id_vals = 1e-6 * np.exp(vg)
    b1500.run_vg_sweep.return_value = SweepResult(
        voltages=vg, currents_force=id_vals, currents_sense=id_vals * 0.9,
    )

    return IdVgTest(b1500, prober, data_manager, small_grid, id_vg_config)


class TestIdVg:
    def test_name(self, id_vg_test):
        assert id_vg_test.name == "Id-Vg"

    def test_run_on_device(self, id_vg_test):
        result = id_vg_test.run_on_device(0, 0)
        assert result["traces"] == 2  # two Vd values
        assert result["vd_values"] == [0.05, 0.5]

    def test_sweep_called_per_vd(self, id_vg_test):
        id_vg_test.run_on_device(0, 0)
        assert id_vg_test._b1500.run_vg_sweep.call_count == 2

    def test_csv_saved(self, id_vg_test, data_manager):
        id_vg_test.run_on_device(1, 2)
        # Should have saved CSVs for each Vd value
        csvs = list(data_manager.run_dir.glob("*.csv"))
        assert len(csvs) >= 2

    def test_plot_saved(self, id_vg_test, data_manager):
        id_vg_test.run_on_device(0, 0)
        plots = list(data_manager.plot_dir.glob("*.png"))
        assert len(plots) >= 1

    def test_run_on_working_devices(self, id_vg_test, small_grid):
        small_grid.set_status(0, 0, DeviceStatus.WORKING)
        small_grid.set_status(1, 1, DeviceStatus.WORKING)
        small_grid.set_status(2, 2, DeviceStatus.FAILED)

        results = id_vg_test.run_on_working_devices(500, 500)
        assert len(results) == 2
        assert all(r["success"] for r in results)
