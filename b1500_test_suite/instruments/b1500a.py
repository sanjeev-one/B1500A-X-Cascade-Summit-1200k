"""
Keysight B1500A Semiconductor Parameter Analyzer driver.

Wraps PyVISA to provide a clean interface for configuring sweeps,
executing measurements, and parsing results. All FLEX command details
are encapsulated here so that test modules never construct raw SCPI strings.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

import numpy as np

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# VISA resource protocol — allows dependency injection for testing
# ---------------------------------------------------------------------------

@runtime_checkable
class VisaResource(Protocol):
    timeout: int

    def write(self, message: str) -> None: ...
    def read(self) -> str: ...
    def query(self, message: str) -> str: ...
    def close(self) -> None: ...


@runtime_checkable
class VisaResourceManager(Protocol):
    def open_resource(self, resource_name: str, **kwargs) -> VisaResource: ...
    def close(self) -> None: ...


# ---------------------------------------------------------------------------
# Data containers
# ---------------------------------------------------------------------------

@dataclass
class SweepResult:
    """Container for IV sweep measurement data."""
    voltages: np.ndarray = field(default_factory=lambda: np.array([]))
    currents_force: np.ndarray = field(default_factory=lambda: np.array([]))
    currents_sense: np.ndarray = field(default_factory=lambda: np.array([]))
    raw: str = ""

    @property
    def num_points(self) -> int:
        return len(self.voltages)


@dataclass
class CVResult:
    """Container for CV measurement data."""
    dc_bias: np.ndarray = field(default_factory=lambda: np.array([]))
    capacitance: np.ndarray = field(default_factory=lambda: np.array([]))
    conductance: np.ndarray = field(default_factory=lambda: np.array([]))
    raw: str = ""

    @property
    def num_points(self) -> int:
        return len(self.dc_bias)


# ---------------------------------------------------------------------------
# B1500A driver
# ---------------------------------------------------------------------------

class B1500A:
    """High-level driver for the Keysight B1500A."""

    def __init__(
        self,
        resource_manager: VisaResourceManager,
        address: str,
        timeout_ms: int = 5000,
        sweep_timeout_ms: int = 30000,
    ):
        self._rm = resource_manager
        self._address = address
        self._timeout_ms = timeout_ms
        self._sweep_timeout_ms = sweep_timeout_ms
        self._resource: VisaResource | None = None

    # -- connection management -----------------------------------------------

    def connect(self) -> None:
        logger.info("Connecting to B1500A at %s", self._address)
        self._resource = self._rm.open_resource(self._address)
        self._resource.timeout = self._timeout_ms
        self._write("*RST")
        time.sleep(0.5)
        logger.info("B1500A connected and reset")

    def disconnect(self) -> None:
        if self._resource is not None:
            try:
                self._write("CL")
            except Exception:
                pass
            self._resource.close()
            self._resource = None
            logger.info("B1500A disconnected")

    @property
    def connected(self) -> bool:
        return self._resource is not None

    # -- low-level helpers ---------------------------------------------------

    def _write(self, cmd: str) -> None:
        assert self._resource is not None, "Not connected to B1500A"
        logger.debug("B1500A WRITE: %s", cmd)
        self._resource.write(cmd)

    def _query(self, cmd: str) -> str:
        assert self._resource is not None, "Not connected to B1500A"
        logger.debug("B1500A QUERY: %s", cmd)
        resp = self._resource.query(cmd)
        logger.debug("B1500A RESP:  %s", resp[:200])
        return resp

    def _read(self) -> str:
        assert self._resource is not None, "Not connected to B1500A"
        resp = self._resource.read()
        logger.debug("B1500A READ:  %s", resp[:200])
        return resp

    def _check_error(self, context: str = "") -> None:
        err = self._query("ERRX?")
        if "+0," not in err:
            raise RuntimeError(f"B1500A error{' (' + context + ')' if context else ''}: {err}")

    # -- channel management --------------------------------------------------

    def enable_channels(self, *channels: int) -> None:
        ch_str = ",".join(str(c) for c in channels)
        self._write(f"CN {ch_str}")
        logger.info("Enabled channels: %s", ch_str)

    def disable_all(self) -> None:
        self._write("CL")
        logger.info("All channels disabled")

    # -- IV sweep configuration & execution ----------------------------------

    def configure_iv_sweep(
        self,
        force_channel: int,
        sense_channel: int,
        v_start: float,
        v_stop: float,
        steps: int,
        compliance: float,
    ) -> None:
        """Configure a staircase voltage sweep on force_channel, with sense_channel at 0 V."""
        self.enable_channels(force_channel, sense_channel)
        self._write("FMT 1,1")
        self._write(f"MM 2,{force_channel},{sense_channel}")
        self._write(f"WV {force_channel},1,0,{v_start},{v_stop},{steps},{compliance}")
        self._write(f"DV {sense_channel},0,0,{compliance}")
        self._check_error("configure_iv_sweep")
        logger.info(
            "IV sweep configured: ch%d %.3f→%.3f V, %d steps, compliance %.3e A",
            force_channel, v_start, v_stop, steps, compliance,
        )

    def configure_vg_sweep(
        self,
        gate_channel: int,
        drain_channel: int,
        vg_start: float,
        vg_stop: float,
        vg_steps: int,
        vd_bias: float,
        compliance: float,
    ) -> None:
        """Configure a gate voltage sweep with fixed drain bias (Id-Vg measurement)."""
        self.enable_channels(gate_channel, drain_channel)
        self._write("FMT 1,1")
        self._write(f"MM 2,{gate_channel},{drain_channel}")
        self._write(f"WV {gate_channel},1,0,{vg_start},{vg_stop},{vg_steps},{compliance}")
        self._write(f"DV {drain_channel},0,{vd_bias},{compliance}")
        self._check_error("configure_vg_sweep")
        logger.info(
            "Vg sweep configured: gate ch%d %.2f→%.2f V, drain ch%d at %.3f V",
            gate_channel, vg_start, vg_stop, drain_channel, vd_bias,
        )

    def apply_dc_stress(
        self,
        channel: int,
        voltage: float,
        duration_s: float,
        compliance: float,
    ) -> None:
        """Apply a constant DC voltage stress for a duration, then turn off."""
        self.enable_channels(channel)
        self._write(f"DV {channel},0,{voltage},{compliance}")
        self._check_error("apply_dc_stress")
        logger.info("Stress applied: ch%d at %.3f V for %.1f s", channel, voltage, duration_s)
        time.sleep(duration_s)
        self._write(f"DV {channel},0,0,{compliance}")
        logger.info("Stress removed from ch%d", channel)

    def execute_sweep(self) -> str:
        """Execute the configured measurement and return raw data string."""
        assert self._resource is not None, "Not connected"
        self._resource.timeout = self._sweep_timeout_ms
        self._write("XE")
        raw = self._read()
        self._resource.timeout = self._timeout_ms
        self._check_error("execute_sweep")
        return raw

    def run_iv_sweep(
        self,
        force_channel: int,
        sense_channel: int,
        v_start: float,
        v_stop: float,
        steps: int,
        compliance: float,
    ) -> SweepResult:
        """Configure, execute, and parse a full IV sweep in one call."""
        self.configure_iv_sweep(force_channel, sense_channel, v_start, v_stop, steps, compliance)
        raw = self.execute_sweep()
        return self.parse_iv_data(raw, force_channel, sense_channel)

    def run_vg_sweep(
        self,
        gate_channel: int,
        drain_channel: int,
        vg_start: float,
        vg_stop: float,
        vg_steps: int,
        vd_bias: float,
        compliance: float,
    ) -> SweepResult:
        """Configure, execute, and parse a full Id-Vg sweep in one call."""
        self.configure_vg_sweep(gate_channel, drain_channel, vg_start, vg_stop, vg_steps, vd_bias, compliance)
        raw = self.execute_sweep()
        return self.parse_iv_data(raw, gate_channel, drain_channel)

    # -- CV measurement ------------------------------------------------------

    def configure_cv_sweep(
        self,
        cmu_channel: int,
        dc_start: float,
        dc_stop: float,
        dc_steps: int,
        ac_freq_hz: float,
        ac_amplitude_v: float,
    ) -> None:
        """Configure a CV sweep on the CMU."""
        self.enable_channels(cmu_channel)
        self._write("FMT 1,1")
        self._write(f"MM 17,{cmu_channel}")
        self._write(f"ACV {cmu_channel},{ac_amplitude_v}")
        self._write(f"FC {cmu_channel},{ac_freq_hz}")
        self._write(f"MCPV {cmu_channel},1,0,{dc_start},{dc_stop},{dc_steps}")
        self._check_error("configure_cv_sweep")
        logger.info(
            "CV sweep configured: ch%d DC %.2f→%.2f V, %d steps, AC %.0f Hz %.3f V",
            cmu_channel, dc_start, dc_stop, dc_steps, ac_freq_hz, ac_amplitude_v,
        )

    def run_cv_sweep(
        self,
        cmu_channel: int,
        dc_start: float,
        dc_stop: float,
        dc_steps: int,
        ac_freq_hz: float,
        ac_amplitude_v: float,
    ) -> CVResult:
        """Configure, execute, and parse a full CV sweep."""
        self.configure_cv_sweep(cmu_channel, dc_start, dc_stop, dc_steps, ac_freq_hz, ac_amplitude_v)
        raw = self.execute_sweep()
        return self.parse_cv_data(raw)

    # -- data parsing --------------------------------------------------------

    @staticmethod
    def parse_iv_data(raw: str, force_channel: int, sense_channel: int) -> SweepResult:
        """
        Parse B1500A comma-separated output into structured arrays.

        Token format: "NAI+1.234E-03"
          [0] = status (N=normal, C=compliance, etc.)
          [1] = channel letter (A=ch1, B=ch2, C=ch3, ...)
          [2] = data type (I=current, V=voltage)
          [3:] = numeric value
        """
        force_letter = chr(ord("A") + force_channel - 1)
        sense_letter = chr(ord("A") + sense_channel - 1)

        tokens = raw.strip().split(",")

        voltages = []
        currents_force = []
        currents_sense = []

        for tok in tokens:
            tok = tok.strip()
            if len(tok) < 4:
                continue
            channel = tok[1]
            data_type = tok[2]
            try:
                value = float(tok[3:])
            except ValueError:
                logger.warning("Could not parse token: %s", tok)
                continue

            if data_type == "V":
                voltages.append(value)
            elif channel == force_letter and data_type == "I":
                currents_force.append(value)
            elif channel == sense_letter and data_type == "I":
                currents_sense.append(value)

        n = min(len(voltages), len(currents_force), len(currents_sense))
        return SweepResult(
            voltages=np.array(voltages[:n]),
            currents_force=np.array(currents_force[:n]),
            currents_sense=np.array(currents_sense[:n]),
            raw=raw,
        )

    @staticmethod
    def parse_cv_data(raw: str) -> CVResult:
        """
        Parse CV measurement output.

        CMU returns Cp-G format by default: capacitance and conductance pairs
        with corresponding DC bias voltages.
        """
        tokens = raw.strip().split(",")

        dc_bias = []
        capacitance = []
        conductance = []

        for tok in tokens:
            tok = tok.strip()
            if len(tok) < 4:
                continue
            data_type = tok[2]
            try:
                value = float(tok[3:])
            except ValueError:
                logger.warning("Could not parse CV token: %s", tok)
                continue

            if data_type == "V":
                dc_bias.append(value)
            elif data_type == "C":
                capacitance.append(value)
            elif data_type == "G":
                conductance.append(value)

        n = min(len(dc_bias), len(capacitance), len(conductance))
        return CVResult(
            dc_bias=np.array(dc_bias[:n]),
            capacitance=np.array(capacitance[:n]),
            conductance=np.array(conductance[:n]),
            raw=raw,
        )
