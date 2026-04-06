"""Tests for configuration loading and validation."""

import os
import tempfile

import pytest
import yaml

from b1500_test_suite.core.config import load_config, TestSuiteConfig


class TestLoadConfig:
    def test_load_default_config(self):
        """Loading the project's config.yaml should succeed."""
        cfg = load_config("config.yaml")
        assert isinstance(cfg, TestSuiteConfig)
        assert cfg.grid.rows == 10
        assert cfg.grid.cols == 10

    def test_config_instruments(self):
        cfg = load_config("config.yaml")
        assert cfg.instruments.force_channel == 2
        assert cfg.instruments.sense_channel == 3
        assert cfg.instruments.cmu_channel == 6

    def test_config_grid(self):
        cfg = load_config("config.yaml")
        assert cfg.grid.total_devices == 100
        assert cfg.grid.pitch_x_um == 500
        assert cfg.grid.pitch_y_um == 500

    def test_config_tests_enabled(self):
        cfg = load_config("config.yaml")
        assert cfg.tests.chip_scan.enabled is True
        assert cfg.tests.id_vg.enabled is True
        assert cfg.tests.id_recovery.enabled is True
        assert cfg.tests.cv.enabled is True

    def test_config_chip_scan_params(self):
        cfg = load_config("config.yaml")
        cs = cfg.tests.chip_scan
        assert cs.sweep_start_v == 0.0
        assert cs.sweep_stop_v == 0.05
        assert cs.contact_threshold_a == 1e-6

    def test_config_idvg_params(self):
        cfg = load_config("config.yaml")
        iv = cfg.tests.id_vg
        assert iv.vg_start == -2.0
        assert iv.vg_stop == 2.0
        assert len(iv.vd_values) == 3

    def test_config_recovery_params(self):
        cfg = load_config("config.yaml")
        ir = cfg.tests.id_recovery
        assert ir.stress_voltage_v == 3.0
        assert ir.num_cycles == 5

    def test_config_cv_params(self):
        cfg = load_config("config.yaml")
        cv = cfg.tests.cv
        assert cv.ac_frequency_hz == 100000
        assert cv.dc_bias_steps == 101

    def test_missing_config_raises(self):
        with pytest.raises(FileNotFoundError):
            load_config("nonexistent_config.yaml")

    def test_custom_config(self, tmp_path):
        """Loading a custom YAML should parse correctly."""
        custom = {
            "instruments": {
                "prober": {"address": "GPIB0::1::INSTR"},
                "b1500a": {"address": "USB0::TEST"},
                "channels": {"force": 4, "sense": 5, "cmu": 6},
            },
            "grid": {"rows": 5, "cols": 5, "pitch_x_um": 200, "pitch_y_um": 200},
            "output": {"data_dir": "./out", "csv_enabled": True, "plot_enabled": False, "plot_dir": "./out/p"},
            "web": {"host": "127.0.0.1", "port": 9000},
            "logging": {"level": "INFO", "file": "./out/log.txt"},
            "tests": {
                "chip_scan": {"enabled": True, "sweep_start_v": 0, "sweep_stop_v": 0.1,
                               "sweep_steps": 10, "compliance_a": 0.005, "contact_threshold_a": 5e-7},
                "id_vg": {"enabled": False, "vg_start": -1, "vg_stop": 1, "vg_steps": 50,
                           "vd_values": [0.1], "compliance_a": 0.01, "gate_channel": 4, "drain_channel": 5},
                "id_recovery": {"enabled": False, "stress_voltage_v": 2, "stress_duration_s": 5,
                                 "recovery_vg_start": -0.5, "recovery_vg_stop": 0.5, "recovery_vg_steps": 20,
                                 "vd_bias_v": 0.1, "compliance_a": 0.01, "num_cycles": 3,
                                 "delay_between_cycles_s": 1, "gate_channel": 4, "drain_channel": 5},
                "cv": {"enabled": False, "dc_bias_start_v": -1, "dc_bias_stop_v": 1, "dc_bias_steps": 50,
                        "ac_frequency_hz": 50000, "ac_amplitude_v": 0.02, "cmu_channel": 6},
            },
        }
        cfg_path = tmp_path / "test_config.yaml"
        with open(cfg_path, "w") as f:
            yaml.dump(custom, f)

        cfg = load_config(cfg_path)
        assert cfg.grid.rows == 5
        assert cfg.instruments.force_channel == 4
        assert cfg.tests.id_vg.enabled is False
        assert cfg.web.port == 9000
