"""Tests for the Prober driver."""

import pytest
from unittest.mock import MagicMock

from b1500_test_suite.instruments.prober import Prober, Position


class TestProberConnection:
    def test_connect(self, mock_resource_manager, mock_visa_resource):
        p = Prober(mock_resource_manager, "GPIB1::28::INSTR", delay_after_move_s=0)
        p.connect()
        assert p.connected
        mock_visa_resource.write.assert_called_with("*cls")

    def test_disconnect(self, mock_resource_manager, mock_visa_resource):
        p = Prober(mock_resource_manager, "GPIB1::28::INSTR", delay_after_move_s=0)
        p.connect()
        p.disconnect()
        assert not p.connected

    def test_initial_position(self, mock_resource_manager):
        p = Prober(mock_resource_manager, "GPIB1::28::INSTR", delay_after_move_s=0)
        assert p.position.row == 0
        assert p.position.col == 0


class TestProberMovement:
    def test_move_relative(self, mock_resource_manager, mock_visa_resource):
        p = Prober(mock_resource_manager, "GPIB1::28::INSTR", delay_after_move_s=0)
        p.connect()
        p.move_relative(500, -500)

        writes = [c.args[0] for c in mock_visa_resource.write.call_args_list]
        assert any(":mov:rel 2 500 -500 0" in w for w in writes)

    def test_move_to_device(self, mock_resource_manager, mock_visa_resource):
        p = Prober(mock_resource_manager, "GPIB1::28::INSTR", delay_after_move_s=0)
        p.connect()

        p.move_to_device(0, 1, pitch_x=500, pitch_y=500)
        assert p.position.row == 0
        assert p.position.col == 1

        writes = [c.args[0] for c in mock_visa_resource.write.call_args_list]
        assert any("500" in w and "0" in w for w in writes[1:])

    def test_move_to_device_tracks_position(self, mock_resource_manager, mock_visa_resource):
        p = Prober(mock_resource_manager, "GPIB1::28::INSTR", delay_after_move_s=0)
        p.connect()

        p.move_to_device(1, 2, 500, 500)
        assert p.position == Position(1, 2)

        p.move_to_device(0, 0, 500, 500)
        assert p.position == Position(0, 0)

    def test_return_to_origin(self, mock_resource_manager, mock_visa_resource):
        p = Prober(mock_resource_manager, "GPIB1::28::INSTR", delay_after_move_s=0)
        p.connect()

        p.move_to_device(3, 4, 500, 500)
        p.return_to_origin(500, 500)
        assert p.position == Position(0, 0)

    def test_no_move_when_already_at_target(self, mock_resource_manager, mock_visa_resource):
        p = Prober(mock_resource_manager, "GPIB1::28::INSTR", delay_after_move_s=0)
        p.connect()

        initial_call_count = mock_visa_resource.write.call_count
        p.move_to_device(0, 0, 500, 500)
        # Should not have written any move command
        assert mock_visa_resource.write.call_count == initial_call_count

    def test_reset_position(self, mock_resource_manager, mock_visa_resource):
        p = Prober(mock_resource_manager, "GPIB1::28::INSTR", delay_after_move_s=0)
        p.connect()
        p.move_to_device(2, 3, 500, 500)
        p.reset_position()
        assert p.position == Position(0, 0)
