import tempfile
import unittest
from pathlib import Path

from backend.app import create_app
from backend import monitoring_zones
from tests.examiner_client import TestClient


class MonitoringZonesTests(unittest.TestCase):
    def test_persist_and_reject_changes_during_running_session(self):
        with tempfile.TemporaryDirectory() as folder:
            config = {"driver":[0.1,0.1,0.5,0.6], "cabin":{"test":[0.2,0.1,0.7,0.9]}}
            with TestClient(create_app(folder, serve_ui=False)) as client:
                self.assertEqual(client.post("/api/cameras/zones",json=config).json(), config)
                self.assertFalse(client.get("/api/state").json()["verification"]["fully_verified"])
                client.post("/api/session/start")
                self.assertEqual(client.post("/api/cameras/zones",json=config).status_code, 409)
                client.post("/api/session/end")
                invalid = {**config, "driver":[0.9,0.9,0.5,0.5]}
                self.assertEqual(client.post("/api/cameras/zones",json=invalid).status_code, 422)
            with TestClient(create_app(folder, serve_ui=False)) as client:
                self.assertEqual(client.get("/api/state").json()["monitoring_zones"],config)

    def test_invalid_geometry_fails_before_persistence(self):
        for cabin in ({}, {"x":[0.8,0.8,0.3,0.9]}, {"":[0,0,1,1]}, {"x":[0,0,float("nan"),1]}):
            with self.assertRaises(ValueError):
                monitoring_zones.validate([0,0,1,1],cabin)
