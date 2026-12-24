import socket
import threading
import time

import reverse_geocoder
from gpsdclient import GPSDClient
from ovos_utils.log import LOG
from timezonefinder import TimezoneFinder
from ovos_config.config import update_assistant_config
from ovos_plugin_manager.phal import PHALPlugin
from ovos_bus_client.message import Message


class GPSDPlugin(PHALPlugin):
    def __init__(self, bus=None, config=None):
        super().__init__(bus, 'ovos-phal-plugin-gpsd', config)
        places = self.config.get("decimal_places", 3)
        self.location = {}
        self.tf = TimezoneFinder()
        self.gps = GPSDaemon(decimal_places=places)
        self.gps.on_location_update = self.on_location_update
        self.gps.start()

    def shutdown(self):
        super().shutdown()
        self.gps.stop()

    def get_tz(self, lat, lon):
        try:
            tz = self.tf.timezone_at(lat=lat, lng=lon)
            return {"code": tz, "name": tz}
        except:
            return {}

    @staticmethod
    def reverse_geocode(lat, lon):
        try:
            geocode = reverse_geocoder.search((lat, lon))[0]
            return {
                "code": geocode["admin2"],
                "name": geocode["name"],
                "state": {
                    "code": geocode["cc"],
                    "name": geocode["admin1"],
                    "country": {
                        "code": geocode["cc"],
                        "name": geocode["cc"],
                    }
                }
            }
        except:
            return {}

    def on_location_update(self, lat, lon):
        LOG.debug(f"Latitude: {lat} Longitude: {lon}")
        # use self.gps for extra decimal places
        self.location["coordinate"] = {
            "latitude": self.gps.lat,
            "longitude": self.gps.lon
        }
        tz = self.get_tz(lat=self.gps.lat, lon=self.gps.lon)
        LOG.debug(f"Timezone: {tz}")
        if tz:
            self.location["timezone"] = tz
        geocode = self.reverse_geocode(self.gps.lat, self.gps.lon)
        LOG.debug(f"Geocode: {geocode}")
        if geocode:
            self.location["city"] = geocode

        # store the location and send configuration.patch with only the changed key
        update_assistant_config(config={"location": self.location}, bus=self.bus)
        self.bus.emit(Message("configuration.updated"))


class GPSDaemon(threading.Thread):
    # seconds between two tries to reach gpsd, doubled after each failure
    MIN_WAIT = 1
    MAX_WAIT = 60

    def __init__(self, decimal_places=5, host="127.0.0.1", port=2947, daemonic=True):
        super(GPSDaemon, self).__init__(daemon=daemonic)
        self._stopping = threading.Event()
        self.client = GPSDClient(host=host, port=port)
        self.data_points = []
        self.decimal_places = decimal_places
        self.speed = self.alt = self.lat = self.lon = None

    def on_location_update(self, lat, lon):
        LOG.debug(f"Latitude: {lat} Longitude: {lon}")

    def run(self) -> None:
        wait = self.MIN_WAIT
        while not self._stopping.is_set():
            try:
                for result in self.client.dict_stream():
                    wait = self.MIN_WAIT
                    self.on_report(result)
                error = "gpsd closed the connection"
            except (OSError, ValueError) as e:  # no connection, or a broken line
                error = repr(e)
            if self._stopping.is_set():
                break
            # one warning for each outage, because gpsd can be absent for good
            log = LOG.warning if wait == self.MIN_WAIT else LOG.debug
            log(f"Lost gpsd, next try in {wait} seconds: {error}")
            self._stopping.wait(wait)
            wait = min(wait * 2, self.MAX_WAIT)
        self.client.close()

    def stop(self, timeout=5):
        """End the thread, also while it waits for gpsd."""
        self._stopping.set()
        deadline = time.monotonic() + timeout
        while self.is_alive() and time.monotonic() < deadline:
            # the thread can open its socket after the first pass
            sock = self.client.sock
            if sock:
                try:
                    sock.shutdown(socket.SHUT_RDWR)  # wakes a blocked read
                except OSError:  # closed already
                    pass
            self.join(0.1)

    def on_report(self, result):
        # gpsd leaves "lat" out when it has no fix, and 0 is the equator
        if result["class"] != "TPV" or "lat" not in result:
            return
        prev_lat = self.lat
        prev_lon = self.lon

        # keep a rolling average to smooth results
        self.data_points.append(result)
        self.data_points = self.data_points[-15:]
        self.lat = sum(float(s.get("lat", 0)) for s in self.data_points) / len(self.data_points)
        self.lon = sum(float(s.get("lon", 0)) for s in self.data_points) / len(self.data_points)
        self.speed = sum(float(s.get("speed", 0)) for s in self.data_points) / len(self.data_points)
        self.alt = sum(float(s.get("alt", 0)) for s in self.data_points) / len(self.data_points)

        # location update event
        rounded_lat = round(self.lat, self.decimal_places)
        rounded_lon = round(self.lon, self.decimal_places)
        if prev_lat is None or \
                rounded_lat != round(prev_lat, self.decimal_places) or \
                rounded_lon != round(prev_lon, self.decimal_places):
            self.on_location_update(rounded_lat, rounded_lon)
