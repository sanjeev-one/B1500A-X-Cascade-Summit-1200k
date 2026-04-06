"""Tests for the web application."""

import json

import pytest

from b1500_test_suite.web.app import create_app


@pytest.fixture
def app_client(sample_config):
    """Create a test client for the Flask app."""
    app, socketio = create_app(sample_config)
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


class TestWebRoutes:
    def test_index(self, app_client):
        resp = app_client.get("/")
        assert resp.status_code == 200
        assert b"B1500A Test Suite" in resp.data

    def test_api_config(self, app_client):
        resp = app_client.get("/api/config")
        assert resp.status_code == 200
        data = json.loads(resp.data)
        assert data["grid"]["rows"] == 3
        assert data["grid"]["cols"] == 3

    def test_api_state_initial(self, app_client):
        resp = app_client.get("/api/state")
        assert resp.status_code == 200
        data = json.loads(resp.data)
        assert data["phase"] == "idle"

    def test_start_without_hardware(self, app_client):
        resp = app_client.post("/api/start")
        assert resp.status_code == 200

    def test_demo_endpoint(self, app_client):
        resp = app_client.post("/api/demo")
        assert resp.status_code == 200
        data = json.loads(resp.data)
        assert data["status"] == "demo_started"

    def test_duplicate_start_rejected(self, app_client):
        app_client.post("/api/demo")
        import time
        time.sleep(0.1)
        resp = app_client.post("/api/demo")
        assert resp.status_code == 409


class TestWebUI:
    def test_html_structure(self, app_client):
        resp = app_client.get("/")
        html = resp.data.decode()
        assert "chip-grid" in html
        assert "iv-chart" in html
        assert "recovery-chart" in html
        assert "cv-chart" in html
        assert "Run Demo" in html
        assert "Run Tests" in html

    def test_css_loaded(self, app_client):
        resp = app_client.get("/static/css/style.css")
        assert resp.status_code == 200
        assert b"--bg-primary" in resp.data

    def test_js_loaded(self, app_client):
        resp = app_client.get("/static/js/dashboard.js")
        assert resp.status_code == 200
        assert b"socket" in resp.data

    def test_chart_tabs_present(self, app_client):
        resp = app_client.get("/")
        html = resp.data.decode()
        assert "IV / Id-Vg" in html
        assert "Recovery" in html
        assert "CV" in html

    def test_flow_steps_present(self, app_client):
        resp = app_client.get("/")
        html = resp.data.decode()
        assert "Chip Scan" in html
        assert "Id-Vg" in html
        assert "Id Recovery" in html

    def test_grid_legend_present(self, app_client):
        resp = app_client.get("/")
        html = resp.data.decode()
        assert "Untested" in html
        assert "Working" in html
        assert "Failed" in html

    def test_dark_theme_variables(self, app_client):
        resp = app_client.get("/static/css/style.css")
        css = resp.data.decode()
        assert "#0d1117" in css  # bg-primary
        assert "#161b22" in css  # bg-secondary
        assert "#e6edf3" in css  # text-primary
