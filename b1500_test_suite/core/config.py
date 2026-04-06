"""
Configuration loader.

Reads config.yaml and produces strongly-typed dataclass objects
that the rest of the suite uses. Validation happens at load time.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class InstrumentConfig:
    prober_address: str
    prober_timeout_ms: int
    prober_delay_s: float
    b1500a_address: str
    b1500a_timeout_ms: int
    b1500a_sweep_timeout_ms: int
    force_channel: int
    sense_channel: int
    cmu_channel: int


@dataclass
class GridConfig:
    rows: int
    cols: int
    pitch_x_um: float
    pitch_y_um: float

    @property
    def total_devices(self) -> int:
        return self.rows * self.cols


@dataclass
class OutputConfig:
    data_dir: str
    csv_enabled: bool
    plot_enabled: bool
    plot_dir: str


@dataclass
class WebConfig:
    host: str
    port: int


@dataclass
class LoggingConfig:
    level: str
    file: str


@dataclass
class ChipScanConfig:
    enabled: bool
    sweep_start_v: float
    sweep_stop_v: float
    sweep_steps: int
    compliance_a: float
    contact_threshold_a: float


@dataclass
class IdVgConfig:
    enabled: bool
    vg_start: float
    vg_stop: float
    vg_steps: int
    vd_values: list[float]
    compliance_a: float
    gate_channel: int
    drain_channel: int


@dataclass
class IdRecoveryConfig:
    enabled: bool
    stress_voltage_v: float
    stress_duration_s: float
    recovery_vg_start: float
    recovery_vg_stop: float
    recovery_vg_steps: int
    vd_bias_v: float
    compliance_a: float
    num_cycles: int
    delay_between_cycles_s: float
    gate_channel: int
    drain_channel: int


@dataclass
class CVConfig:
    enabled: bool
    dc_bias_start_v: float
    dc_bias_stop_v: float
    dc_bias_steps: int
    ac_frequency_hz: float
    ac_amplitude_v: float
    cmu_channel: int


@dataclass
class TestsConfig:
    chip_scan: ChipScanConfig
    id_vg: IdVgConfig
    id_recovery: IdRecoveryConfig
    cv: CVConfig


@dataclass
class TestSuiteConfig:
    instruments: InstrumentConfig
    grid: GridConfig
    output: OutputConfig
    web: WebConfig
    logging: LoggingConfig
    tests: TestsConfig


def _get(d: dict[str, Any], *keys: str, default: Any = None) -> Any:
    """Nested dict access."""
    for k in keys:
        if isinstance(d, dict):
            d = d.get(k, default)
        else:
            return default
    return d


def load_config(path: str | Path = "config.yaml") -> TestSuiteConfig:
    """Load and validate the YAML configuration file."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with open(path) as f:
        raw = yaml.safe_load(f)

    inst = raw.get("instruments", {})
    prober = inst.get("prober", {})
    b1500 = inst.get("b1500a", {})
    channels = inst.get("channels", {})

    g = raw.get("grid", {})
    out = raw.get("output", {})
    web_raw = raw.get("web", {})
    log_raw = raw.get("logging", {})
    tests_raw = raw.get("tests", {})

    cs = tests_raw.get("chip_scan", {})
    iv = tests_raw.get("id_vg", {})
    ir = tests_raw.get("id_recovery", {})
    cv_raw = tests_raw.get("cv", {})

    return TestSuiteConfig(
        instruments=InstrumentConfig(
            prober_address=prober.get("address", "GPIB1::28::INSTR"),
            prober_timeout_ms=prober.get("timeout_ms", 60000),
            prober_delay_s=prober.get("delay_after_move_s", 1.0),
            b1500a_address=b1500.get("address", ""),
            b1500a_timeout_ms=b1500.get("timeout_ms", 5000),
            b1500a_sweep_timeout_ms=b1500.get("sweep_timeout_ms", 30000),
            force_channel=channels.get("force", 2),
            sense_channel=channels.get("sense", 3),
            cmu_channel=channels.get("cmu", 6),
        ),
        grid=GridConfig(
            rows=g.get("rows", 10),
            cols=g.get("cols", 10),
            pitch_x_um=g.get("pitch_x_um", 500),
            pitch_y_um=g.get("pitch_y_um", 500),
        ),
        output=OutputConfig(
            data_dir=out.get("data_dir", "./data"),
            csv_enabled=out.get("csv_enabled", True),
            plot_enabled=out.get("plot_enabled", True),
            plot_dir=out.get("plot_dir", "./data/plots"),
        ),
        web=WebConfig(
            host=web_raw.get("host", "0.0.0.0"),
            port=web_raw.get("port", 5000),
        ),
        logging=LoggingConfig(
            level=log_raw.get("level", "DEBUG"),
            file=log_raw.get("file", "./data/test_suite.log"),
        ),
        tests=TestsConfig(
            chip_scan=ChipScanConfig(
                enabled=cs.get("enabled", True),
                sweep_start_v=cs.get("sweep_start_v", 0.0),
                sweep_stop_v=cs.get("sweep_stop_v", 0.05),
                sweep_steps=cs.get("sweep_steps", 25),
                compliance_a=cs.get("compliance_a", 0.01),
                contact_threshold_a=cs.get("contact_threshold_a", 1e-6),
            ),
            id_vg=IdVgConfig(
                enabled=iv.get("enabled", True),
                vg_start=iv.get("vg_start", -2.0),
                vg_stop=iv.get("vg_stop", 2.0),
                vg_steps=iv.get("vg_steps", 101),
                vd_values=iv.get("vd_values", [0.05, 0.5, 1.0]),
                compliance_a=iv.get("compliance_a", 0.01),
                gate_channel=iv.get("gate_channel", 2),
                drain_channel=iv.get("drain_channel", 3),
            ),
            id_recovery=IdRecoveryConfig(
                enabled=ir.get("enabled", True),
                stress_voltage_v=ir.get("stress_voltage_v", 3.0),
                stress_duration_s=ir.get("stress_duration_s", 10.0),
                recovery_vg_start=ir.get("recovery_vg_start", -1.0),
                recovery_vg_stop=ir.get("recovery_vg_stop", 1.0),
                recovery_vg_steps=ir.get("recovery_vg_steps", 51),
                vd_bias_v=ir.get("vd_bias_v", 0.05),
                compliance_a=ir.get("compliance_a", 0.01),
                num_cycles=ir.get("num_cycles", 5),
                delay_between_cycles_s=ir.get("delay_between_cycles_s", 2.0),
                gate_channel=ir.get("gate_channel", 2),
                drain_channel=ir.get("drain_channel", 3),
            ),
            cv=CVConfig(
                enabled=cv_raw.get("enabled", True),
                dc_bias_start_v=cv_raw.get("dc_bias_start_v", -2.0),
                dc_bias_stop_v=cv_raw.get("dc_bias_stop_v", 2.0),
                dc_bias_steps=cv_raw.get("dc_bias_steps", 101),
                ac_frequency_hz=cv_raw.get("ac_frequency_hz", 100000),
                ac_amplitude_v=cv_raw.get("ac_amplitude_v", 0.03),
                cmu_channel=cv_raw.get("cmu_channel", 6),
            ),
        ),
    )
