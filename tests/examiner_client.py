"""Authenticate fixture requests with the disposable runtime's examiner identity."""
import base64
from fastapi.testclient import TestClient as BaseClient


class TestClient(BaseClient):
    def __enter__(self):
        super().__enter__()
        password = (self.app.state.runtime_folder / "examiner-password.txt").read_text()
        self.headers["Authorization"] = "Basic " + base64.b64encode(("examiner:"+password).encode()).decode()
        return self
