"""The plugin turns a gpsd report into a location patch on the bus."""
import json
import os
import threading
import unittest
from unittest.mock import patch

from fake_gpsd import FakeGpsd
from gpsdclient import GPSDClient
from ovos_plugin_manager.phal import find_phal_plugins
from ovos_utils.fakebus import FakeBus

# the TPV example of the gpsd_json(5) manual page, in the Swiss Alps
TPV = {"class": "TPV", "device": "/dev/pts/1", "time": "2005-06-08T10:34:48.283Z",
       "ept": 0.005, "lat": 46.498293369, "lon": 7.567411672, "alt": 1343.127,
       "eph": 36.000, "epv": 32.321, "track": 10.3788, "speed": 0.091,
       "climb": -0.085, "mode": 3}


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
        config_dir = os.path.join(os.environ["XDG_CONFIG_HOME"], "mycroft")
        with open(os.path.join(config_dir, "runtime.conf")) as f:
            self.assertEqual(json.load(f), {"location": location})
        self.assertFalse(os.path.exists(os.path.join(config_dir, "mycroft.conf")))


if __name__ == "__main__":
    unittest.main()
