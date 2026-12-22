"""The plugin turns a gpsd report into a location patch on the bus."""
import json
import os
import socket
import tempfile
import threading
import unittest
from unittest.mock import patch

# ovos-config reads the paths at import, and the plugin writes a config file
CONFIG_HOME = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = CONFIG_HOME

from gpsdclient import GPSDClient
from ovos_plugin_manager.phal import find_phal_plugins
from ovos_utils.fakebus import FakeBus

VERSION = {"class": "VERSION", "release": "3.25", "rev": "3.25",
           "proto_major": 3, "proto_minor": 15}
# the TPV example of the gpsd_json(5) manual page, in the Swiss Alps
TPV = {"class": "TPV", "device": "/dev/pts/1", "time": "2005-06-08T10:34:48.283Z",
       "ept": 0.005, "lat": 46.498293369, "lon": 7.567411672, "alt": 1343.127,
       "eph": 36.000, "epv": 32.321, "track": 10.3788, "speed": 0.091,
       "climb": -0.085, "mode": 3}


class FakeGpsd:
    """A gpsd that sends each client the same reports."""

    def __init__(self, *reports):
        self.reports = reports
        self.client = None
        self.server = socket.create_server(("127.0.0.1", 0))
        self.port = self.server.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        self.client, _ = self.server.accept()
        for report in (VERSION, *self.reports):
            line = json.dumps(report, separators=(",", ":"))  # as gpsd does
            self.client.sendall(line.encode() + b"\n")

    def close(self):
        if self.client:
            self.client.close()
        self.server.close()


class TestGpsdReport(unittest.TestCase):

    def test_a_report_sets_the_location(self):
        gpsd = FakeGpsd(TPV)
        self.addCleanup(gpsd.close)
        bus = FakeBus()
        patches, updated = [], threading.Event()
        bus.on("configuration.patch", lambda m: patches.append(m.data))
        bus.on("configuration.updated", lambda m: updated.set())
        plugin = find_phal_plugins()["ovos-phal-plugin-gpsd"]

        with patch("ovos_phal_plugin_gpsd.GPSDClient",
                   lambda host, port: GPSDClient(host=host, port=gpsd.port)):
            plugin(bus=bus, config={"decimal_places": 3})
            self.assertTrue(updated.wait(120))

        # Adelboden is the nearest entry of the GeoNames list, at 0.9 km
        location = {
            "coordinate": {"latitude": 46.498293369, "longitude": 7.567411672},
            "timezone": {"code": "Europe/Zurich", "name": "Europe/Zurich"},
            "city": {"code": "Frutigen-Niedersimmental District",
                     "name": "Adelboden",
                     "state": {"code": "CH", "name": "Bern",
                               "country": {"code": "CH", "name": "CH"}}},
        }
        self.assertEqual(patches, [{"config": {"location": location}}])
        with open(os.path.join(CONFIG_HOME, "mycroft", "runtime.conf")) as f:
            self.assertEqual(json.load(f), {"location": location})
        self.assertFalse(os.path.exists(
            os.path.join(CONFIG_HOME, "mycroft", "mycroft.conf")))


if __name__ == "__main__":
    unittest.main()
