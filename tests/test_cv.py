"""Tests for the CV test module."""

import numpy as np
import pytest
from unittest.mock import MagicMock

from b1500_test_suite.core.config import CVConfig
from b1500_test_suite.core.grid import ChipGrid, DeviceStatus
from b1500_test_suite.instruments.b1500a import B1500A, CVResult
from b1500_test_suite.instruments.prober import Prober
from b1500_test_suite.tests_hw.cv import CVTest


@pytest.fixture
def cv_config():
    return CVConfig(
        enabled=True,
        dc_bias_start_v=-2.0,
        dc_bias_stop_v=2.0,
        dc_bias_steps=11,
        ac_frequency_hz=100000,
        ac_amplitude_v=0.03,
        cmu_channel=6,
    )


@pytest.fixture
def cv_test(data_manager, small_grid, cv_config):
    b1500 = MagicMock(spec=B1500A)
    prober = MagicMock(spec=Prober)

    dc = np.linspace(-2, 2, 11)
    cap = np.ones(11) * 100e-12
    g = np.ones(11) * 1e-6
    b1500.run_cv_sweep.return_value = CVResult(
        dc_bias=dc, capacitance=cap, conductance=g,
    )

    return CVTest(b1500, prober, data_manager, small_grid, cv_config)


class TestCV:
    def test_name(self, cv_test):
        assert cv_test.name == "CV"

    def test_run_on_device(self, cv_test):
        result = cv_test.run_on_device(0, 0)
        assert result["num_points"] == 11
        assert result["max_capacitance"] == pytest.approx(100e-12)

    def test_csv_saved(self, cv_test, data_manager):
        cv_test.run_on_device(0, 0)
        csvs = list(data_manager.run_dir.glob("*.csv"))
        assert len(csvs) >= 1

    def test_plot_saved(self, cv_test, data_manager):
        cv_test.run_on_device(0, 0)
        plots = list(data_manager.plot_dir.glob("*.png"))
        assert len(plots) >= 1

    def test_cv_sweep_called(self, cv_test):
        cv_test.run_on_device(0, 0)
        cv_test._b1500.run_cv_sweep.assert_called_once()

    def test_run_on_working_devices(self, cv_test, small_grid):
        small_grid.set_status(0, 0, DeviceStatus.WORKING)
        small_grid.set_status(2, 1, DeviceStatus.WORKING)
        results = cv_test.run_on_working_devices(500, 500)
        assert len(results) == 2
        assert all(r["success"] for r in results)
