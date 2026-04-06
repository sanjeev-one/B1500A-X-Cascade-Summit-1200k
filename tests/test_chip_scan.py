"""Tests for the ChipScan test module."""

import numpy as np
import pytest
from unittest.mock import MagicMock, patch

from b1500_test_suite.core.config import ChipScanConfig
from b1500_test_suite.core.data_manager import DataManager
from b1500_test_suite.core.grid import ChipGrid, DeviceStatus
from b1500_test_suite.instruments.b1500a import B1500A, SweepResult
from b1500_test_suite.instruments.prober import Prober
from b1500_test_suite.tests_hw.chip_scan import ChipScanTest


@pytest.fixture
def chip_scan_config():
    return ChipScanConfig(
        enabled=True,
        sweep_start_v=0.0,
        sweep_stop_v=0.05,
        sweep_steps=25,
        compliance_a=0.01,
        contact_threshold_a=1e-6,
    )


@pytest.fixture
def mock_b1500():
    b = MagicMock(spec=B1500A)
    return b


@pytest.fixture
def mock_prober():
    p = MagicMock(spec=Prober)
    return p


@pytest.fixture
def chip_scan(mock_b1500, mock_prober, data_manager, small_grid, chip_scan_config):
    return ChipScanTest(
        mock_b1500, mock_prober, data_manager, small_grid,
        chip_scan_config, force_channel=2, sense_channel=3,
    )


class TestContactCheck:
    def test_connected_device(self, chip_scan):
        v = np.linspace(0, 0.05, 25)
        i = v / 100  # 100 Ω resistance
        connected, resistance = chip_scan.check_contact(v, i)
        assert connected is True
        assert resistance == pytest.approx(100.0, rel=0.01)

    def test_open_circuit(self, chip_scan):
        v = np.linspace(0, 0.05, 25)
        i = np.ones(25) * 1e-12  # sub-threshold noise
        connected, resistance = chip_scan.check_contact(v, i)
        assert connected is False
        assert resistance is None

    def test_empty_data(self, chip_scan):
        connected, resistance = chip_scan.check_contact(np.array([]), np.array([]))
        assert connected is False
        assert resistance is None

    def test_threshold_boundary(self, chip_scan):
        v = np.array([0.05])
        i_below = np.array([9e-7])  # below 1 µA threshold
        i_above = np.array([1.1e-6])  # above 1 µA threshold

        assert chip_scan.check_contact(v, i_below)[0] is False
        assert chip_scan.check_contact(v, i_above)[0] is True


class TestChipScanExecution:
    def test_run_on_device_working(self, chip_scan, mock_b1500, small_grid):
        v = np.linspace(0, 0.05, 5)
        i_force = v / 100
        i_sense = -i_force
        mock_b1500.run_iv_sweep.return_value = SweepResult(
            voltages=v, currents_force=i_force, currents_sense=i_sense,
        )

        result = chip_scan.run_on_device(0, 0)
        assert result["connected"] is True
        assert result["resistance"] is not None
        assert small_grid.get_device(0, 0).status == DeviceStatus.WORKING

    def test_run_on_device_failed(self, chip_scan, mock_b1500, small_grid):
        v = np.linspace(0, 0.05, 5)
        i_force = np.ones(5) * 1e-12
        i_sense = np.ones(5) * -1e-12
        mock_b1500.run_iv_sweep.return_value = SweepResult(
            voltages=v, currents_force=i_force, currents_sense=i_sense,
        )

        result = chip_scan.run_on_device(1, 1)
        assert result["connected"] is False
        assert small_grid.get_device(1, 1).status == DeviceStatus.FAILED

    def test_full_scan_counts(self, chip_scan, mock_b1500, small_grid, mock_prober):
        def make_result(*args, **kwargs):
            v = np.linspace(0, 0.05, 5)
            i = v / 100  # all working
            return SweepResult(voltages=v, currents_force=i, currents_sense=-i)

        mock_b1500.run_iv_sweep.side_effect = make_result
        summary = chip_scan.run_full_scan(500, 500)

        assert summary["total"] == 9
        assert summary["working"] == 9
        assert summary["failed"] == 0
        assert summary["yield_pct"] == pytest.approx(100.0)

    def test_full_scan_mixed(self, chip_scan, mock_b1500, small_grid, mock_prober):
        call_count = [0]

        def make_result(*args, **kwargs):
            call_count[0] += 1
            v = np.linspace(0, 0.05, 5)
            if call_count[0] % 2 == 0:
                i = np.ones(5) * 1e-12  # fail
            else:
                i = v / 100  # pass
            return SweepResult(voltages=v, currents_force=i, currents_sense=-i)

        mock_b1500.run_iv_sweep.side_effect = make_result
        summary = chip_scan.run_full_scan(500, 500)

        assert summary["total"] == 9
        assert summary["working"] == 5  # odd calls (1,3,5,7,9)
        assert summary["failed"] == 4

    def test_name(self, chip_scan):
        assert chip_scan.name == "Chip Scan"
