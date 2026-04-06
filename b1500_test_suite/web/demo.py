"""
Demo / simulation mode for the web dashboard.

Provides fake VISA resources that generate realistic-looking semiconductor
measurement data. Allows the full UI to be tested without any hardware.
"""

from __future__ import annotations

import logging
import math
import random
import time

import numpy as np

from b1500_test_suite.core.config import TestSuiteConfig

logger = logging.getLogger(__name__)


class DemoVisaResource:
    """Simulated VISA resource that generates realistic B1500A/prober responses."""

    def __init__(self, address: str, config: TestSuiteConfig):
        self.timeout = 5000
        self._address = address
        self._config = config
        self._is_b1500 = "USB" in address or "0x0957" in address
        self._sweep_config: dict | None = None
        self._cv_mode = False

    def write(self, message: str) -> None:
        time.sleep(0.01)

        if message.startswith("WV"):
            parts = message.split(",")
            if len(parts) >= 7:
                self._sweep_config = {
                    "channel": int(parts[0].split()[-1]) if " " in parts[0] else 2,
                    "v_start": float(parts[3]),
                    "v_stop": float(parts[4]),
                    "steps": int(parts[5]),
                }
                self._cv_mode = False

        if message.startswith("MM 17"):
            self._cv_mode = True

        if message.startswith("MCPV"):
            parts = message.split(",")
            if len(parts) >= 6:
                self._sweep_config = {
                    "dc_start": float(parts[3]),
                    "dc_stop": float(parts[4]),
                    "steps": int(parts[5]),
                }

    def read(self) -> str:
        if not self._is_b1500:
            return "OK"

        if self._cv_mode:
            return self._generate_cv_data()

        return self._generate_iv_data()

    def query(self, message: str) -> str:
        if "ERRX" in message:
            return '+0,"No Error."'
        if "*IDN" in message:
            return "Keysight,B1500A,DEMO,1.0"
        return ""

    def close(self) -> None:
        pass

    def _generate_iv_data(self) -> str:
        """Generate realistic IV sweep data."""
        cfg = self._sweep_config or {"v_start": 0, "v_stop": 0.05, "steps": 25, "channel": 2}

        v_start = cfg.get("v_start", 0)
        v_stop = cfg.get("v_stop", 0.05)
        steps = cfg.get("steps", 25)
        ch = cfg.get("channel", 2)

        force_letter = chr(ord("A") + ch - 1)
        sense_ch = ch + 1
        sense_letter = chr(ord("A") + sense_ch - 1)

        voltages = np.linspace(v_start, v_stop, steps)

        is_working = random.random() < 0.7

        tokens = []
        for v in voltages:
            if is_working:
                resistance = random.uniform(10, 10000)
                i_force = v / resistance + random.gauss(0, 1e-9)
                i_sense = -i_force + random.gauss(0, 1e-9)
            else:
                i_force = random.gauss(0, 1e-10)
                i_sense = random.gauss(0, 1e-10)

            tokens.append(f"N{force_letter}V{v:+.6E}")
            tokens.append(f"N{force_letter}I{i_force:+.6E}")
            tokens.append(f"N{sense_letter}I{i_sense:+.6E}")

        time.sleep(0.05)
        return ",".join(tokens)

    def _generate_cv_data(self) -> str:
        """Generate realistic CV sweep data."""
        cfg = self._sweep_config or {"dc_start": -2, "dc_stop": 2, "steps": 101}
        dc_start = cfg.get("dc_start", -2.0)
        dc_stop = cfg.get("dc_stop", 2.0)
        steps = cfg.get("steps", 101)

        biases = np.linspace(dc_start, dc_stop, steps)
        cox = random.uniform(50e-12, 200e-12)
        vfb = random.uniform(-0.5, 0.5)

        tokens = []
        for vdc in biases:
            x = (vdc - vfb) * 3
            c = cox / (1 + max(0, -x) * 0.5) + random.gauss(0, cox * 0.01)
            g = abs(c * 2 * math.pi * 100000 * 0.01) + random.gauss(0, 1e-9)

            ch_letter = chr(ord("A") + 5)
            tokens.append(f"N{ch_letter}V{vdc:+.6E}")
            tokens.append(f"N{ch_letter}C{c:+.6E}")
            tokens.append(f"N{ch_letter}G{g:+.6E}")

        time.sleep(0.05)
        return ",".join(tokens)


class DemoResourceManager:
    """Simulated VISA resource manager."""

    def __init__(self, config: TestSuiteConfig):
        self._config = config

    def open_resource(self, resource_name: str, **kwargs) -> DemoVisaResource:
        logger.info("DEMO: Opening simulated resource %s", resource_name)
        return DemoVisaResource(resource_name, self._config)

    def close(self) -> None:
        pass
