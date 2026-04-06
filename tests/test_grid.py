"""Tests for the ChipGrid model."""

import pytest

from b1500_test_suite.core.grid import ChipGrid, DeviceStatus, DeviceInfo


class TestChipGrid:
    def test_creation(self, small_grid):
        assert small_grid.rows == 3
        assert small_grid.cols == 3
        assert small_grid.total_devices == 9

    def test_all_initially_untested(self, small_grid):
        for r in range(3):
            for c in range(3):
                dev = small_grid.get_device(r, c)
                assert dev.status == DeviceStatus.UNTESTED

    def test_set_status_working(self, small_grid):
        small_grid.set_status(0, 0, DeviceStatus.WORKING, resistance=50.0)
        dev = small_grid.get_device(0, 0)
        assert dev.status == DeviceStatus.WORKING
        assert dev.resistance == 50.0

    def test_set_status_failed(self, small_grid):
        small_grid.set_status(1, 1, DeviceStatus.FAILED)
        assert small_grid.get_device(1, 1).status == DeviceStatus.FAILED

    def test_working_count(self, small_grid):
        small_grid.set_status(0, 0, DeviceStatus.WORKING)
        small_grid.set_status(0, 1, DeviceStatus.WORKING)
        small_grid.set_status(1, 0, DeviceStatus.FAILED)
        assert small_grid.num_working == 2
        assert small_grid.num_failed == 1

    def test_get_working_devices(self, small_grid):
        small_grid.set_status(0, 0, DeviceStatus.WORKING)
        small_grid.set_status(2, 2, DeviceStatus.WORKING)
        working = small_grid.get_working_devices()
        assert len(working) == 2
        coords = {(d.row, d.col) for d in working}
        assert (0, 0) in coords
        assert (2, 2) in coords

    def test_serpentine_order(self, small_grid):
        order = list(small_grid.serpentine_order())
        assert len(order) == 9
        assert order[0] == (0, 0)
        assert order[1] == (0, 1)
        assert order[2] == (0, 2)
        # Row 1 goes right-to-left
        assert order[3] == (1, 2)
        assert order[4] == (1, 1)
        assert order[5] == (1, 0)
        # Row 2 goes left-to-right
        assert order[6] == (2, 0)
        assert order[7] == (2, 1)
        assert order[8] == (2, 2)

    def test_working_serpentine(self, small_grid):
        small_grid.set_status(0, 0, DeviceStatus.WORKING)
        small_grid.set_status(1, 2, DeviceStatus.WORKING)
        small_grid.set_status(2, 1, DeviceStatus.WORKING)
        small_grid.set_status(0, 1, DeviceStatus.FAILED)

        ws = list(small_grid.working_devices_serpentine())
        assert len(ws) == 3
        assert ws[0] == (0, 0)
        assert ws[1] == (1, 2)
        assert ws[2] == (2, 1)

    def test_to_dict(self, small_grid):
        small_grid.set_status(0, 0, DeviceStatus.WORKING, 42.0)
        d = small_grid.to_dict()
        assert d["rows"] == 3
        assert d["cols"] == 3
        assert d["devices"]["0,0"]["status"] == "working"
        assert d["devices"]["0,0"]["resistance"] == 42.0
        assert d["devices"]["1,1"]["status"] == "untested"

    def test_large_grid(self):
        grid = ChipGrid(10, 10)
        assert grid.total_devices == 100
        order = list(grid.serpentine_order())
        assert len(order) == 100
        assert order[0] == (0, 0)
        # Row 9 is odd -> right-to-left, so last element is (9, 0)
        assert order[99] == (9, 0)
