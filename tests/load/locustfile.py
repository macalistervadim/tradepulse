from __future__ import annotations

import os
from locust import HttpUser, between, task


class TradePulseUser(HttpUser):
    wait_time = between(0.5, 2.0)

    def on_start(self) -> None:
        token = os.getenv("LOAD_TEST_TOKEN", "")
        self.headers = {"Authorization": f"Bearer {token}"} if token else {}

    @task(5)
    def list_assets(self) -> None:
        self.client.get(
            "/api/v1/assets?limit=20",
            headers=self.headers,
            name="GET /api/v1/assets",
        )

    @task(1)
    def request_summary(self) -> None:
        asset_id = os.getenv("LOAD_TEST_ASSET_ID", "1")
        with self.client.post(
            f"/api/v1/assets/{asset_id}/summary",
            headers=self.headers,
            name="POST /api/v1/assets/{id}/summary",
            catch_response=True,
        ) as response:
            if response.status_code in (202, 429):
                response.success()
            else:
                response.failure(f"Unexpected status: {response.status_code}")
