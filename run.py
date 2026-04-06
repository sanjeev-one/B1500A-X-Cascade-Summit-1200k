#!/usr/bin/env python3
"""
Command-line entry point for the B1500A test suite.

Usage:
  python run.py                    # Run tests with default config
  python run.py --config my.yaml   # Run with custom config
  python run.py --web              # Launch web dashboard
  python run.py --web --port 8080  # Dashboard on custom port
"""

import argparse
import logging
import sys
from pathlib import Path

from b1500_test_suite.core.config import load_config


def setup_logging(config):
    """Configure logging to both console and file."""
    log_dir = Path(config.logging.file).parent
    log_dir.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=getattr(logging, config.logging.level.upper(), logging.DEBUG),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(config.logging.file, mode="a"),
        ],
    )


def run_tests(config):
    """Run the test suite in CLI mode."""
    from b1500_test_suite.orchestrator import Orchestrator

    orch = Orchestrator(config)
    results = orch.run()

    print("\n" + "=" * 60)
    print("  TEST SUITE RESULTS")
    print("=" * 60)

    if "chip_scan" in results:
        cs = results["chip_scan"]
        print(f"  Chip Scan: {cs['working']}/{cs['total']} working ({cs['yield_pct']:.1f}% yield)")

    if "id_vg" in results:
        n = len(results["id_vg"])
        ok = sum(1 for r in results["id_vg"] if r.get("success"))
        print(f"  Id-Vg:     {ok}/{n} completed")

    if "id_recovery" in results:
        n = len(results["id_recovery"])
        ok = sum(1 for r in results["id_recovery"] if r.get("success"))
        print(f"  Recovery:  {ok}/{n} completed")

    if "cv" in results:
        n = len(results["cv"])
        ok = sum(1 for r in results["cv"] if r.get("success"))
        print(f"  CV:        {ok}/{n} completed")

    print("=" * 60)
    return results


def run_web(config):
    """Launch the web dashboard."""
    from b1500_test_suite.web.app import create_app

    app, socketio = create_app(config)
    socketio.run(app, host=config.web.host, port=config.web.port,
                 debug=False, allow_unsafe_werkzeug=True)


def main():
    parser = argparse.ArgumentParser(description="B1500A Semiconductor Test Suite")
    parser.add_argument("--config", default="config.yaml", help="Path to config YAML")
    parser.add_argument("--web", action="store_true", help="Launch web dashboard")
    parser.add_argument("--port", type=int, help="Override web server port")
    args = parser.parse_args()

    config = load_config(args.config)

    if args.port:
        config.web.port = args.port

    setup_logging(config)

    if args.web:
        run_web(config)
    else:
        run_tests(config)


if __name__ == "__main__":
    main()
