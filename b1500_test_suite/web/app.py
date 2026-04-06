"""
Flask + SocketIO web application for the test suite dashboard.

Provides:
  - Real-time chip grid visualization (working / failed devices)
  - Live measurement graphs as data comes in
  - Test flow progress indicator
  - Control panel to start/stop test runs
"""

from __future__ import annotations

import json
import logging
import threading
from typing import Any

from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO

from b1500_test_suite.core.config import TestSuiteConfig
from b1500_test_suite.orchestrator import Orchestrator

logger = logging.getLogger(__name__)


def create_app(config: TestSuiteConfig) -> tuple[Flask, SocketIO]:
    """Create and configure the Flask app with SocketIO."""
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config["SECRET_KEY"] = "b1500-test-suite"

    socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

    orchestrator: Orchestrator | None = None
    run_thread: threading.Thread | None = None

    def emit_event(event: str, data: dict[str, Any]) -> None:
        """Bridge between orchestrator events and SocketIO."""
        socketio.emit(event, data)

    @app.route("/")
    def index():
        return render_template("index.html", config={
            "grid": {"rows": config.grid.rows, "cols": config.grid.cols},
            "tests": {
                "chip_scan": config.tests.chip_scan.enabled,
                "id_vg": config.tests.id_vg.enabled,
                "id_recovery": config.tests.id_recovery.enabled,
                "cv": config.tests.cv.enabled,
            },
        })

    @app.route("/api/config")
    def get_config():
        return jsonify({
            "grid": {"rows": config.grid.rows, "cols": config.grid.cols,
                      "pitch_x": config.grid.pitch_x_um, "pitch_y": config.grid.pitch_y_um},
            "tests": {
                "chip_scan": config.tests.chip_scan.enabled,
                "id_vg": config.tests.id_vg.enabled,
                "id_recovery": config.tests.id_recovery.enabled,
                "cv": config.tests.cv.enabled,
            },
        })

    @app.route("/api/state")
    def get_state():
        nonlocal orchestrator
        if orchestrator is None:
            return jsonify({"phase": "idle"})
        return jsonify({
            "state": orchestrator.state.to_dict(),
            "grid": orchestrator.grid.to_dict(),
        })

    @app.route("/api/start", methods=["POST"])
    def start_run():
        nonlocal orchestrator, run_thread

        if run_thread and run_thread.is_alive():
            return jsonify({"error": "Test run already in progress"}), 409

        orchestrator = Orchestrator(config, event_callback=emit_event)

        def run_in_background():
            try:
                orchestrator.run()
            except Exception as e:
                logger.exception("Background run failed: %s", e)
                socketio.emit("run_error", {"error": str(e)})

        run_thread = threading.Thread(target=run_in_background, daemon=True)
        run_thread.start()

        return jsonify({"status": "started"})

    @app.route("/api/demo", methods=["POST"])
    def start_demo():
        """Start a demo run with simulated instruments (no real hardware)."""
        nonlocal orchestrator, run_thread

        if run_thread and run_thread.is_alive():
            return jsonify({"error": "Test run already in progress"}), 409

        from b1500_test_suite.web.demo import DemoResourceManager
        rm = DemoResourceManager(config)
        orchestrator = Orchestrator(config, resource_manager=rm, event_callback=emit_event)

        def run_demo():
            try:
                orchestrator.run()
            except Exception as e:
                logger.exception("Demo run failed: %s", e)
                socketio.emit("run_error", {"error": str(e)})

        run_thread = threading.Thread(target=run_demo, daemon=True)
        run_thread.start()

        return jsonify({"status": "demo_started"})

    @socketio.on("connect")
    def handle_connect():
        logger.info("Client connected")
        if orchestrator:
            socketio.emit("state_update", {
                "state": orchestrator.state.to_dict(),
                "grid": orchestrator.grid.to_dict(),
            })

    return app, socketio
