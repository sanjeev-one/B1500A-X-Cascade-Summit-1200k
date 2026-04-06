"""Tests for the DataManager."""

import csv
from pathlib import Path

import numpy as np
import pytest

from b1500_test_suite.core.data_manager import DataManager


class TestCSVExport:
    def test_save_csv(self, data_manager):
        path = data_manager.save_csv(
            "test.csv",
            ["A", "B", "C"],
            [[1, 2, 3], [4, 5, 6]],
        )
        assert path.exists()
        with open(path) as f:
            reader = csv.reader(f)
            rows = list(reader)
        assert rows[0] == ["A", "B", "C"]
        assert rows[1] == ["1", "2", "3"]
        assert rows[2] == ["4", "5", "6"]

    def test_save_csv_with_device_prefix(self, data_manager):
        path = data_manager.save_csv(
            "test.csv",
            ["X"],
            [[1]],
            device_row=3,
            device_col=7,
        )
        assert "dev_r3_c7" in path.name

    def test_save_csv_numpy(self, data_manager):
        data = np.array([[1.1, 2.2], [3.3, 4.4]])
        path = data_manager.save_csv("np_test.csv", ["A", "B"], data)
        assert path.exists()
        with open(path) as f:
            reader = csv.reader(f)
            rows = list(reader)
        assert len(rows) == 3  # header + 2 data rows
        assert float(rows[1][0]) == pytest.approx(1.1)

    def test_save_iv_csv(self, data_manager):
        v = np.linspace(0, 0.05, 5)
        i = v / 100
        path = data_manager.save_iv_csv("chip_scan", v, i, device_row=0, device_col=0)
        assert path.exists()
        with open(path) as f:
            reader = csv.reader(f)
            rows = list(reader)
        assert rows[0] == ["Voltage_V", "Current_A"]
        assert len(rows) == 6

    def test_save_iv_csv_with_extras(self, data_manager):
        v = np.array([0.0, 0.01, 0.02])
        i = np.array([1e-6, 2e-6, 3e-6])
        i_sense = np.array([-1e-6, -2e-6, -3e-6])
        path = data_manager.save_iv_csv(
            "test", v, i, 1, 2,
            extra_headers=["I_Sense"],
            extra_columns=[i_sense],
        )
        with open(path) as f:
            reader = csv.reader(f)
            rows = list(reader)
        assert rows[0] == ["Voltage_V", "Current_A", "I_Sense"]

    def test_save_cv_csv(self, data_manager):
        dc = np.linspace(-2, 2, 5)
        cap = np.ones(5) * 100e-12
        g = np.ones(5) * 1e-6
        path = data_manager.save_cv_csv(dc, cap, g, device_row=2, device_col=3)
        assert path.exists()
        assert "dev_r2_c3" in path.name

    def test_save_chip_scan_summary(self, data_manager):
        grid_data = {
            "rows": 2, "cols": 2,
            "devices": {
                "0,0": {"row": 0, "col": 0, "status": "working", "resistance": 100},
                "0,1": {"row": 0, "col": 1, "status": "failed", "resistance": None},
                "1,0": {"row": 1, "col": 0, "status": "working", "resistance": 50},
                "1,1": {"row": 1, "col": 1, "status": "untested", "resistance": None},
            },
        }
        path = data_manager.save_chip_scan_summary(grid_data)
        assert path.exists()
        with open(path) as f:
            reader = csv.reader(f)
            rows = list(reader)
        assert rows[0] == ["Row", "Col", "Status", "Resistance_Ohm"]
        assert len(rows) == 5  # header + 4 devices


class TestPlotGeneration:
    def test_generate_plot(self, data_manager):
        x = np.linspace(0, 1, 10)
        y = x ** 2
        path = data_manager.generate_plot(
            x, y,
            xlabel="X", ylabel="Y",
            title="Test Plot",
            filename="test.png",
        )
        assert path.exists()
        assert path.suffix == ".png"

    def test_generate_plot_with_device(self, data_manager):
        x = np.linspace(-2, 2, 10)
        y = np.abs(x)
        path = data_manager.generate_plot(
            x, y,
            xlabel="Vg", ylabel="Id",
            title="Test",
            filename="test.png",
            device_row=1,
            device_col=2,
        )
        assert "dev_r1_c2" in path.name

    def test_generate_log_plot(self, data_manager):
        x = np.linspace(-2, 2, 10)
        y = np.abs(x) + 1e-10
        path = data_manager.generate_plot(
            x, y,
            xlabel="Vg", ylabel="|Id|",
            title="Log",
            filename="log.png",
            log_y=True,
        )
        assert path.exists()

    def test_generate_plot_with_extra_traces(self, data_manager):
        x = np.linspace(0, 1, 10)
        y = x
        extras = [
            (x, x**2, "squared"),
            (x, x**3, "cubed"),
        ]
        path = data_manager.generate_plot(
            x, y, "X", "Y", "Multi", "multi.png",
            extra_traces=extras,
        )
        assert path.exists()


class TestDataManagerInit:
    def test_run_id_format(self, data_manager):
        assert len(data_manager.run_id) == 15  # YYYYMMDD_HHMMSS

    def test_directories_created(self, data_manager):
        assert data_manager.run_dir.exists()
        assert data_manager.plot_dir.exists()
