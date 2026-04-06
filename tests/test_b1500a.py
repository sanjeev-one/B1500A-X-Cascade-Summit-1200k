"""Tests for the B1500A driver."""

import numpy as np
import pytest
from unittest.mock import MagicMock, call

from b1500_test_suite.instruments.b1500a import B1500A, SweepResult, CVResult
from tests.conftest import make_iv_raw_data, make_open_circuit_data, make_cv_raw_data


class TestB1500AConnection:
    def test_connect(self, mock_resource_manager, mock_visa_resource):
        b = B1500A(mock_resource_manager, "USB0::TEST", timeout_ms=5000)
        b.connect()
        assert b.connected
        mock_resource_manager.open_resource.assert_called_once_with("USB0::TEST")
        mock_visa_resource.write.assert_any_call("*RST")

    def test_disconnect(self, mock_resource_manager, mock_visa_resource):
        b = B1500A(mock_resource_manager, "USB0::TEST")
        b.connect()
        b.disconnect()
        assert not b.connected
        mock_visa_resource.write.assert_any_call("CL")
        mock_visa_resource.close.assert_called_once()

    def test_disconnect_when_not_connected(self, mock_resource_manager):
        b = B1500A(mock_resource_manager, "USB0::TEST")
        b.disconnect()  # should not raise


class TestB1500AParseIV:
    def test_parse_normal_data(self):
        raw = make_iv_raw_data(force_ch=2, sense_ch=3, steps=5, resistance=100)
        result = B1500A.parse_iv_data(raw, 2, 3)
        assert isinstance(result, SweepResult)
        assert result.num_points == 5
        assert len(result.voltages) == 5
        assert len(result.currents_force) == 5
        assert len(result.currents_sense) == 5

    def test_parse_voltage_range(self):
        raw = make_iv_raw_data(v_start=0.0, v_stop=0.05, steps=5)
        result = B1500A.parse_iv_data(raw, 2, 3)
        assert result.voltages[0] == pytest.approx(0.0, abs=1e-8)
        assert result.voltages[-1] == pytest.approx(0.05, abs=1e-8)

    def test_parse_current_sign(self):
        raw = make_iv_raw_data(resistance=100, steps=5)
        result = B1500A.parse_iv_data(raw, 2, 3)
        # Force current should be positive for positive voltage
        assert result.currents_force[-1] > 0
        # Sense current should be negative
        assert result.currents_sense[-1] < 0

    def test_parse_empty_string(self):
        result = B1500A.parse_iv_data("", 2, 3)
        assert result.num_points == 0

    def test_parse_different_channels(self):
        raw = make_iv_raw_data(force_ch=4, sense_ch=5, steps=3)
        result = B1500A.parse_iv_data(raw, 4, 5)
        assert result.num_points == 3

    def test_raw_stored(self):
        raw = make_iv_raw_data(steps=3)
        result = B1500A.parse_iv_data(raw, 2, 3)
        assert result.raw == raw


class TestB1500AParseCV:
    def test_parse_cv_data(self):
        raw = make_cv_raw_data(steps=5)
        result = B1500A.parse_cv_data(raw)
        assert isinstance(result, CVResult)
        assert result.num_points == 5
        assert len(result.dc_bias) == 5
        assert len(result.capacitance) == 5
        assert len(result.conductance) == 5

    def test_cv_bias_range(self):
        raw = make_cv_raw_data(dc_start=-2.0, dc_stop=2.0, steps=5)
        result = B1500A.parse_cv_data(raw)
        assert result.dc_bias[0] == pytest.approx(-2.0, abs=1e-4)
        assert result.dc_bias[-1] == pytest.approx(2.0, abs=1e-4)

    def test_cv_capacitance_positive(self):
        raw = make_cv_raw_data(cox=100e-12, steps=5)
        result = B1500A.parse_cv_data(raw)
        assert all(c > 0 for c in result.capacitance)

    def test_cv_empty(self):
        result = B1500A.parse_cv_data("")
        assert result.num_points == 0


class TestB1500ASweepConfiguration:
    def test_configure_iv_sweep(self, mock_resource_manager, mock_visa_resource):
        b = B1500A(mock_resource_manager, "USB0::TEST")
        b.connect()
        b.configure_iv_sweep(2, 3, 0.0, 0.05, 25, 0.01)

        writes = [c.args[0] for c in mock_visa_resource.write.call_args_list]
        assert any("CN 2,3" in w for w in writes)
        assert any("FMT 1,1" in w for w in writes)
        assert any("MM 2,2,3" in w for w in writes)
        assert any("WV" in w for w in writes)
        assert any("DV" in w for w in writes)

    def test_configure_vg_sweep(self, mock_resource_manager, mock_visa_resource):
        b = B1500A(mock_resource_manager, "USB0::TEST")
        b.connect()
        b.configure_vg_sweep(2, 3, -2.0, 2.0, 101, 0.5, 0.01)

        writes = [c.args[0] for c in mock_visa_resource.write.call_args_list]
        assert any("WV" in w and "-2.0" in w and "2.0" in w for w in writes)
        assert any("DV" in w and "0.5" in w for w in writes)

    def test_enable_channels(self, mock_resource_manager, mock_visa_resource):
        b = B1500A(mock_resource_manager, "USB0::TEST")
        b.connect()
        b.enable_channels(2, 3, 6)
        writes = [c.args[0] for c in mock_visa_resource.write.call_args_list]
        assert any("CN 2,3,6" in w for w in writes)

    def test_error_check_raises(self, mock_resource_manager, mock_visa_resource):
        mock_visa_resource.query.return_value = '+300,"Incorrect parameter"'
        b = B1500A(mock_resource_manager, "USB0::TEST")
        b.connect()
        mock_visa_resource.query.return_value = '+0,"No Error."'
        # Reset query for connect, then set error
        mock_visa_resource.query.return_value = '+300,"Incorrect parameter"'
        with pytest.raises(RuntimeError, match="B1500A error"):
            b.configure_iv_sweep(2, 3, 0, 0.05, 25, 0.01)

    def test_run_iv_sweep_full(self, mock_resource_manager, mock_visa_resource):
        raw = make_iv_raw_data(steps=5)
        mock_visa_resource.read.return_value = raw
        mock_visa_resource.query.return_value = '+0,"No Error."'

        b = B1500A(mock_resource_manager, "USB0::TEST")
        b.connect()
        result = b.run_iv_sweep(2, 3, 0, 0.05, 5, 0.01)

        assert result.num_points == 5
        assert isinstance(result, SweepResult)
