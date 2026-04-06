"""Tests for the Orchestrator."""

import numpy as np
import pytest
from unittest.mock import MagicMock, patch

from b1500_test_suite.core.config import TestSuiteConfig
from b1500_test_suite.core.grid import DeviceStatus
from b1500_test_suite.instruments.b1500a import B1500A, SweepResult, CVResult
from b1500_test_suite.instruments.prober import Prober
from b1500_test_suite.orchestrator import Orchestrator, RunPhase, RunState


class TestRunState:
    def test_initial_state(self):
        s = RunState()
        assert s.phase == RunPhase.IDLE
        assert s.started_at is None

    def test_to_dict(self):
        s = RunState(phase=RunPhase.CHIP_SCAN, progress=5, total_devices=100)
        d = s.to_dict()
        assert d["phase"] == "chip_scan"
        assert d["progress"] == 5
        assert d["total_devices"] == 100


class TestOrchestrator:
    def _make_mock_rm(self, sample_config):
        """Create a mock resource manager that returns realistic data."""
        mock_rm = MagicMock()

        # B1500A resource
        b1500_res = MagicMock()
        b1500_res.timeout = 5000
        b1500_res.query.return_value = '+0,"No Error."'

        def make_iv_read():
            v = np.linspace(0, 0.05, 5)
            i = v / 100
            force_ch = 2
            sense_ch = 3
            fl = chr(ord("A") + force_ch - 1)
            sl = chr(ord("A") + sense_ch - 1)
            tokens = []
            for vi, ii in zip(v, i):
                tokens.extend([
                    f"N{fl}V{vi:+.6E}",
                    f"N{fl}I{ii:+.6E}",
                    f"N{sl}I{-ii:+.6E}",
                ])
            return ",".join(tokens)

        b1500_res.read.return_value = make_iv_read()

        # Prober resource
        prober_res = MagicMock()
        prober_res.timeout = 60000

        def open_resource(addr, **kw):
            if "USB" in addr or "0x0957" in addr:
                return b1500_res
            return prober_res

        mock_rm.open_resource.side_effect = open_resource
        return mock_rm

    def test_connect_disconnect(self, sample_config):
        mock_rm = self._make_mock_rm(sample_config)
        orch = Orchestrator(sample_config, resource_manager=mock_rm)
        orch.connect_instruments()
        assert orch._b1500.connected
        assert orch._prober.connected
        orch.disconnect_instruments()

    def test_run_chip_scan_only(self, sample_config):
        sample_config.tests.id_vg.enabled = False
        sample_config.tests.id_recovery.enabled = False
        sample_config.tests.cv.enabled = False

        mock_rm = self._make_mock_rm(sample_config)
        orch = Orchestrator(sample_config, resource_manager=mock_rm)
        results = orch.run()

        assert "chip_scan" in results
        assert results["chip_scan"]["total"] == 9

    def test_state_tracks_phases(self, sample_config):
        sample_config.tests.id_vg.enabled = False
        sample_config.tests.id_recovery.enabled = False
        sample_config.tests.cv.enabled = False

        mock_rm = self._make_mock_rm(sample_config)
        phases_seen = []

        def track_events(event, data):
            if "state" in data:
                phases_seen.append(data["state"]["phase"])

        orch = Orchestrator(sample_config, resource_manager=mock_rm, event_callback=track_events)
        orch.run()

        assert orch.state.phase == RunPhase.COMPLETE

    def test_run_complete_suite(self, sample_config):
        """Full suite with mocked instruments."""
        mock_rm = self._make_mock_rm(sample_config)
        orch = Orchestrator(sample_config, resource_manager=mock_rm)
        results = orch.run()

        assert "chip_scan" in results
        assert orch.state.phase == RunPhase.COMPLETE
        assert orch.state.finished_at is not None

    def test_grid_accessible(self, sample_config):
        mock_rm = self._make_mock_rm(sample_config)
        orch = Orchestrator(sample_config, resource_manager=mock_rm)
        assert orch.grid.rows == 3
        assert orch.grid.cols == 3
