"""The reader survives a gpsd that is absent, and it stops on request."""
import queue
import socket
import unittest
from unittest.mock import MagicMock, patch

from fake_gpsd import FakeGpsd
from ovos_phal_plugin_gpsd import GPSDaemon, GPSDPlugin
from ovos_utils.fakebus import FakeBus


def tpv(lat, lon):
    return {"class": "TPV", "mode": 3, "lat": lat, "lon": lon}


class TestGpsdConnection(unittest.TestCase):

    def _reader(self, port):
        reader = GPSDaemon(decimal_places=3, port=port)
        reader.MIN_WAIT = 0.05
        self.updates = queue.Queue()
        reader.on_location_update = lambda lat, lon: self.updates.put((lat, lon))
        self.addCleanup(reader.stop)
        return reader

    def test_gpsd_starts_after_the_reader(self):
        with socket.create_server(("127.0.0.1", 0)) as server:
            port = server.getsockname()[1]
        failed = queue.Queue()
        with patch("ovos_phal_plugin_gpsd.LOG.warning", failed.put):
            reader = self._reader(port)
            reader.start()
            self.assertIn("ConnectionRefusedError", failed.get(timeout=30))
        late = FakeGpsd(tpv(46.5, 7.5), port=port)
        self.addCleanup(late.close)
        self.assertEqual(self.updates.get(timeout=30), (46.5, 7.5))

    def test_gpsd_restarts(self):
        first = FakeGpsd(tpv(46.5, 7.5))
        reader = self._reader(first.port)
        reader.start()
        self.assertEqual(self.updates.get(timeout=30), (46.5, 7.5))
        first.close()
        second = FakeGpsd(tpv(46.7, 7.7), port=first.port)
        self.addCleanup(second.close)
        # the mean of both reports
        self.assertEqual(self.updates.get(timeout=30), (46.6, 7.6))

    def test_the_wait_grows_to_a_limit(self):
        reader = GPSDaemon()
        reader.client = MagicMock()
        reader.client.dict_stream.side_effect = ConnectionRefusedError
        waits = []
        reader._stopping = MagicMock()
        reader._stopping.wait = waits.append
        reader._stopping.is_set = lambda: len(waits) == 8
        reader.run()
        self.assertEqual(waits, [1, 2, 4, 8, 16, 32, 60, 60])

    def test_stop_while_gpsd_is_silent(self):
        gpsd = FakeGpsd(tpv(46.5, 7.5))
        self.addCleanup(gpsd.close)
        reader = self._reader(gpsd.port)
        reader.start()
        self.updates.get(timeout=30)
        reader.stop(timeout=30)
        self.assertFalse(reader.is_alive())

    def test_shutdown_stops_a_reader_that_waits(self):
        failed = queue.Queue()
        with patch("ovos_phal_plugin_gpsd.GPSDClient") as client, \
                patch("ovos_phal_plugin_gpsd.LOG.warning", failed.put), \
                patch.object(GPSDaemon, "MIN_WAIT", 600):
            client.return_value.dict_stream.side_effect = ConnectionRefusedError
            plugin = GPSDPlugin(bus=FakeBus(), config={"decimal_places": 3})
            failed.get(timeout=30)
            plugin.shutdown()
            plugin.gps.join(30)
        self.assertFalse(plugin.gps.is_alive())

    def test_the_equator_is_a_location(self):
        reader = self._reader(port=0)
        for report in (tpv(0.0, 32.5), tpv(0.0, 32.5), {"class": "TPV", "mode": 1}):
            reader.on_report(report)
        self.assertEqual(self.updates.get_nowait(), (0.0, 32.5))
        self.assertTrue(self.updates.empty())


if __name__ == "__main__":
    unittest.main()
