"""Shared fixtures for the test suite."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest

from b1500_test_suite.core.config import (
    TestSuiteConfig, InstrumentConfig, GridConfig, OutputConfig,
    WebConfig, LoggingConfig, TestsConfig, ChipScanConfig,
    IdVgConfig, IdRecoveryConfig, CVConfig,
)
from b1500_test_suite.core.data_manager import DataManager
from b1500_test_suite.core.grid import ChipGrid


@pytest.fixture
def tmp_data_dir(tmp_path):
    """Provide a temporary data directory."""
    data_dir = tmp_path / "data"
    plot_dir = tmp_path / "plots"
    data_dir.mkdir()
    plot_dir.mkdir()
    return data_dir, plot_dir


@pytest.fixture
def data_manager(tmp_data_dir):
    """DataManager writing to a temp directory."""
    data_dir, plot_dir = tmp_data_dir
    return DataManager(str(data_dir), str(plot_dir))


@pytest.fixture
def small_grid():
    """A 3x3 grid for testing."""
    return ChipGrid(3, 3)


@pytest.fixture
def mock_visa_resource():
    """Mock VISA resource (instrument)."""
    resource = MagicMock()
    resource.timeout = 5000
    resource.write = MagicMock()
    resource.read = MagicMock(return_value="")
    resource.query = MagicMock(return_value='+0,"No Error."')
    resource.close = MagicMock()
    return resource


@pytest.fixture
def mock_resource_manager(mock_visa_resource):
    """Mock VISA resource manager."""
    rm = MagicMock()
    rm.open_resource = MagicMock(return_value=mock_visa_resource)
    rm.close = MagicMock()
    return rm


def make_iv_raw_data(force_ch=2, sense_ch=3, v_start=0.0, v_stop=0.05, steps=5, resistance=100.0):
    """Generate a realistic B1500A IV sweep raw data string."""
    force_letter = chr(ord("A") + force_ch - 1)
    sense_letter = chr(ord("A") + sense_ch - 1)

    voltages = np.linspace(v_start, v_stop, steps)
    tokens = []
    for v in voltages:
        i_force = v / resistance
        i_sense = -i_force
        tokens.append(f"N{force_letter}V{v:+.6E}")
        tokens.append(f"N{force_letter}I{i_force:+.6E}")
        tokens.append(f"N{sense_letter}I{i_sense:+.6E}")
    return ",".join(tokens)


def make_open_circuit_data(force_ch=2, sense_ch=3, v_start=0.0, v_stop=0.05, steps=5):
    """Generate IV data for an open circuit (no current)."""
    force_letter = chr(ord("A") + force_ch - 1)
    sense_letter = chr(ord("A") + sense_ch - 1)

    voltages = np.linspace(v_start, v_stop, steps)
    tokens = []
    for v in voltages:
        tokens.append(f"N{force_letter}V{v:+.6E}")
        tokens.append(f"N{force_letter}I{1e-12:+.6E}")
        tokens.append(f"N{sense_letter}I{-1e-12:+.6E}")
    return ",".join(tokens)


def make_cv_raw_data(cmu_ch=6, dc_start=-2.0, dc_stop=2.0, steps=5, cox=100e-12):
    """Generate realistic CV sweep raw data."""
    ch_letter = chr(ord("A") + cmu_ch - 1)
    biases = np.linspace(dc_start, dc_stop, steps)
    tokens = []
    for v in biases:
        c = cox / (1 + max(0, -v) * 0.3)
        g = c * 2 * 3.14159 * 100000 * 0.01
        tokens.append(f"N{ch_letter}V{v:+.6E}")
        tokens.append(f"N{ch_letter}C{c:+.6E}")
        tokens.append(f"N{ch_letter}G{g:+.6E}")
    return ",".join(tokens)


@pytest.fixture
def sample_config(tmp_data_dir):
    """Full TestSuiteConfig for testing."""
    data_dir, plot_dir = tmp_data_dir
    return TestSuiteConfig(
        instruments=InstrumentConfig(
            prober_address="GPIB1::28::INSTR",
            prober_timeout_ms=60000,
            prober_delay_s=0.0,
            b1500a_address="USB0::0x0957::0x0001::0001::0::INSTR",
            b1500a_timeout_ms=5000,
            b1500a_sweep_timeout_ms=30000,
            force_channel=2,
            sense_channel=3,
            cmu_channel=6,
        ),
        grid=GridConfig(rows=3, cols=3, pitch_x_um=500, pitch_y_um=500),
        output=OutputConfig(
            data_dir=str(data_dir),
            csv_enabled=True,
            plot_enabled=True,
            plot_dir=str(plot_dir),
        ),
        web=WebConfig(host="0.0.0.0", port=5000),
        logging=LoggingConfig(level="DEBUG", file=str(data_dir / "test.log")),
        tests=TestsConfig(
            chip_scan=ChipScanConfig(
                enabled=True,
                sweep_start_v=0.0,
                sweep_stop_v=0.05,
                sweep_steps=25,
                compliance_a=0.01,
                contact_threshold_a=1e-6,
            ),
            id_vg=IdVgConfig(
                enabled=True,
                vg_start=-2.0,
                vg_stop=2.0,
                vg_steps=51,
                vd_values=[0.05, 0.5],
                compliance_a=0.01,
                gate_channel=2,
                drain_channel=3,
            ),
            id_recovery=IdRecoveryConfig(
                enabled=True,
                stress_voltage_v=3.0,
                stress_duration_s=0.01,
                recovery_vg_start=-1.0,
                recovery_vg_stop=1.0,
                recovery_vg_steps=21,
                vd_bias_v=0.05,
                compliance_a=0.01,
                num_cycles=2,
                delay_between_cycles_s=0.01,
                gate_channel=2,
                drain_channel=3,
            ),
            cv=CVConfig(
                enabled=True,
                dc_bias_start_v=-2.0,
                dc_bias_stop_v=2.0,
                dc_bias_steps=51,
                ac_frequency_hz=100000,
                ac_amplitude_v=0.03,
                cmu_channel=6,
            ),
        ),
    )
