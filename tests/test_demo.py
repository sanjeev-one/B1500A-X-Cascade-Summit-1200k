"""Tests for the demo/simulation mode."""

import pytest

from b1500_test_suite.core.config import load_config
from b1500_test_suite.web.demo import DemoResourceManager, DemoVisaResource


@pytest.fixture
def demo_config():
    return load_config("config.yaml")


@pytest.fixture
def demo_rm(demo_config):
    return DemoResourceManager(demo_config)


class TestDemoResourceManager:
    def test_open_resource(self, demo_rm):
        res = demo_rm.open_resource("USB0::0x0957::0x0001::0001::0::INSTR")
        assert isinstance(res, DemoVisaResource)

    def test_close(self, demo_rm):
        demo_rm.close()  # should not raise


class TestDemoVisaResource:
    def test_write_read_cycle(self, demo_config):
        res = DemoVisaResource("USB0::0x0957::TEST", demo_config)
        res.write("WV 2,1,0,0,0.05,5,0.01")
        data = res.read()
        assert len(data) > 0
        assert "V" in data

    def test_error_query(self, demo_config):
        res = DemoVisaResource("USB0::TEST", demo_config)
        resp = res.query("ERRX?")
        assert "+0" in resp

    def test_idn_query(self, demo_config):
        res = DemoVisaResource("USB0::TEST", demo_config)
        resp = res.query("*IDN?")
        assert "B1500A" in resp

    def test_prober_resource(self, demo_config):
        res = DemoVisaResource("GPIB1::28::INSTR", demo_config)
        res.write("*cls")
        data = res.read()
        assert data == "OK"

    def test_cv_mode(self, demo_config):
        res = DemoVisaResource("USB0::0x0957::TEST", demo_config)
        res.write("MM 17,6")
        res.write("MCPV 6,1,0,-2,2,5")
        data = res.read()
        assert "C" in data
        assert "V" in data

    def test_iv_data_format(self, demo_config):
        res = DemoVisaResource("USB0::0x0957::TEST", demo_config)
        res.write("WV 2,1,0,0,0.05,10,0.01")
        data = res.read()
        tokens = data.split(",")
        # Should have voltage, force current, sense current per step
        assert len(tokens) >= 30  # 10 steps * 3 tokens

    def test_close(self, demo_config):
        res = DemoVisaResource("USB0::TEST", demo_config)
        res.close()  # should not raise
