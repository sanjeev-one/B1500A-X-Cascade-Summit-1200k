"""
Cascade Summit 1200K probe station driver.

Controls stage movement through a VISA/GPIB interface. Movements are always
relative to the current chuck position.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from b1500_test_suite.instruments.b1500a import VisaResource, VisaResourceManager

logger = logging.getLogger(__name__)


@dataclass
class Position:
    """Tracks logical grid position on the chip."""
    row: int = 0
    col: int = 0


class Prober:
    """High-level driver for the Cascade Summit prober."""

    def __init__(
        self,
        resource_manager: VisaResourceManager,
        address: str,
        timeout_ms: int = 60000,
        delay_after_move_s: float = 1.0,
    ):
        self._rm = resource_manager
        self._address = address
        self._timeout_ms = timeout_ms
        self._delay_after_move = delay_after_move_s
        self._resource: VisaResource | None = None
        self._position = Position(0, 0)

    # -- connection management -----------------------------------------------

    def connect(self) -> None:
        logger.info("Connecting to Prober at %s", self._address)
        self._resource = self._rm.open_resource(self._address)
        self._resource.timeout = self._timeout_ms
        self._write("*cls")
        logger.info("Prober connected")

    def disconnect(self) -> None:
        if self._resource is not None:
            self._resource.close()
            self._resource = None
            logger.info("Prober disconnected")

    @property
    def connected(self) -> bool:
        return self._resource is not None

    @property
    def position(self) -> Position:
        return self._position

    # -- low-level helpers ---------------------------------------------------

    def _write(self, cmd: str) -> None:
        assert self._resource is not None, "Not connected to Prober"
        logger.debug("PROBER WRITE: %s", cmd)
        self._resource.write(cmd)

    # -- movement ------------------------------------------------------------

    def move_relative(self, dx_um: float, dy_um: float) -> None:
        """Move the stage by (dx, dy) microns relative to current position."""
        cmd = f":mov:rel 2 {dx_um} {dy_um} 0"
        self._write(cmd)
        time.sleep(self._delay_after_move)
        logger.info("Prober moved by (%.1f, %.1f) µm", dx_um, dy_um)

    def move_to_device(self, row: int, col: int, pitch_x: float, pitch_y: float) -> None:
        """
        Move from the current grid position to the target device.
        Calculates relative displacement from current position.
        """
        delta_col = col - self._position.col
        delta_row = row - self._position.row

        dx = delta_col * pitch_x
        dy = -delta_row * pitch_y  # negative because prober Y typically goes down

        if dx != 0 or dy != 0:
            logger.info(
                "Moving to device (%d, %d) from (%d, %d): dx=%.1f, dy=%.1f µm",
                row, col, self._position.row, self._position.col, dx, dy,
            )
            self.move_relative(dx, dy)

        self._position = Position(row, col)

    def return_to_origin(self, pitch_x: float, pitch_y: float) -> None:
        """Return to grid position (0, 0)."""
        self.move_to_device(0, 0, pitch_x, pitch_y)

    def reset_position(self) -> None:
        """Reset the tracked grid position without moving (use after manual alignment)."""
        self._position = Position(0, 0)
        logger.info("Position tracking reset to (0, 0)")
