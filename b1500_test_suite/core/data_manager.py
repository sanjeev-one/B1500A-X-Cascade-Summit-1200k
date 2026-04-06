"""
Data persistence layer.

Handles CSV export, plot generation, and file organization.
All test data is saved with consistent naming and timestamps.
"""

from __future__ import annotations

import csv
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


class DataManager:
    """Manages data storage, CSV export, and plot generation for the test suite."""

    def __init__(self, data_dir: str = "./data", plot_dir: str = "./data/plots"):
        self._data_dir = Path(data_dir)
        self._plot_dir = Path(plot_dir)
        self._run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self._run_dir = self._data_dir / self._run_id
        self._run_plot_dir = self._plot_dir / self._run_id

        os.makedirs(self._run_dir, exist_ok=True)
        os.makedirs(self._run_plot_dir, exist_ok=True)
        logger.info("Data directory: %s", self._run_dir)
        logger.info("Plot directory: %s", self._run_plot_dir)

    @property
    def run_id(self) -> str:
        return self._run_id

    @property
    def run_dir(self) -> Path:
        return self._run_dir

    @property
    def plot_dir(self) -> Path:
        return self._run_plot_dir

    def save_csv(
        self,
        filename: str,
        headers: list[str],
        data: list[list[Any]] | np.ndarray,
        device_row: int | None = None,
        device_col: int | None = None,
    ) -> Path:
        """
        Save measurement data to a CSV file.

        If device_row/col are given, they are prepended to the filename
        for easy identification.
        """
        if device_row is not None and device_col is not None:
            filename = f"dev_r{device_row}_c{device_col}_{filename}"

        filepath = self._run_dir / filename
        with open(filepath, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            if isinstance(data, np.ndarray):
                for row in data:
                    writer.writerow(row.tolist() if hasattr(row, "tolist") else list(row))
            else:
                writer.writerows(data)

        logger.info("Saved CSV: %s (%d rows)", filepath, len(data))
        return filepath

    def save_iv_csv(
        self,
        test_name: str,
        voltages: np.ndarray,
        currents: np.ndarray,
        device_row: int,
        device_col: int,
        extra_headers: list[str] | None = None,
        extra_columns: list[np.ndarray] | None = None,
    ) -> Path:
        """Save IV curve data to CSV."""
        headers = ["Voltage_V", "Current_A"]
        cols = [voltages, currents]

        if extra_headers and extra_columns:
            headers.extend(extra_headers)
            cols.extend(extra_columns)

        data = np.column_stack(cols)
        return self.save_csv(
            f"{test_name}.csv",
            headers,
            data,
            device_row=device_row,
            device_col=device_col,
        )

    def save_cv_csv(
        self,
        dc_bias: np.ndarray,
        capacitance: np.ndarray,
        conductance: np.ndarray,
        device_row: int,
        device_col: int,
    ) -> Path:
        """Save CV curve data to CSV."""
        data = np.column_stack([dc_bias, capacitance, conductance])
        return self.save_csv(
            "cv.csv",
            ["DC_Bias_V", "Capacitance_F", "Conductance_S"],
            data,
            device_row=device_row,
            device_col=device_col,
        )

    def generate_plot(
        self,
        x: np.ndarray,
        y: np.ndarray,
        xlabel: str,
        ylabel: str,
        title: str,
        filename: str,
        device_row: int | None = None,
        device_col: int | None = None,
        log_y: bool = False,
        extra_traces: list[tuple[np.ndarray, np.ndarray, str]] | None = None,
    ) -> Path:
        """Generate and save a matplotlib plot. Returns the file path."""
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(8, 5))
        ax.plot(x, y, "b-o", markersize=3, label="data" if extra_traces else None)

        if extra_traces:
            colors = ["r", "g", "m", "c", "orange", "brown"]
            for i, (tx, ty, tlabel) in enumerate(extra_traces):
                ax.plot(tx, ty, f"-o", color=colors[i % len(colors)],
                        markersize=3, label=tlabel)
            ax.legend()

        if log_y:
            ax.set_yscale("log")

        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.grid(True, alpha=0.3)
        fig.tight_layout()

        if device_row is not None and device_col is not None:
            filename = f"dev_r{device_row}_c{device_col}_{filename}"

        filepath = self._run_plot_dir / filename
        fig.savefig(filepath, dpi=150)
        plt.close(fig)
        logger.info("Saved plot: %s", filepath)
        return filepath

    def save_chip_scan_summary(self, grid_data: dict) -> Path:
        """Save a summary CSV of the chip scan results."""
        filepath = self._run_dir / "chip_scan_summary.csv"
        with open(filepath, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["Row", "Col", "Status", "Resistance_Ohm"])
            for key, dev in sorted(grid_data["devices"].items()):
                writer.writerow([
                    dev["row"],
                    dev["col"],
                    dev["status"],
                    dev.get("resistance", ""),
                ])
        logger.info("Saved chip scan summary: %s", filepath)
        return filepath
