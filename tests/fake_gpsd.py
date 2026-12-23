"""A gpsd on a free local port."""
import json
import socket
import threading

VERSION = {"class": "VERSION", "release": "3.25", "rev": "3.25",
           "proto_major": 3, "proto_minor": 15}


class FakeGpsd:
    """A gpsd that sends its reports to one client and keeps the connection."""

    def __init__(self, *reports, port=0):
        self.reports = reports
        self.client = None
        self.server = socket.create_server(("127.0.0.1", port))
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
