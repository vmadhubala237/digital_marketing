"""Extensible connector interface for future external advertising platform APIs.

Currently no live OAuth or external ad-platform API calls are active; connectors
report honest disconnected status until credentials and live adapters are configured.
"""
from abc import ABC, abstractmethod
from typing import Any


class AdPlatformConnector(ABC):
    platform_id: str
    display_name: str

    @abstractmethod
    def status(self) -> dict[str, Any]:
        """Return honest live connection capability and readiness metadata."""

    @abstractmethod
    def fetch_campaigns(self, account_id: str) -> list[dict[str, Any]]:
        """Fetch live campaigns from external platform API (future integration)."""


class GoogleAdsConnector(AdPlatformConnector):
    platform_id = "google_ads"
    display_name = "Google Ads API"

    def status(self) -> dict[str, Any]:
        return {
            "id": self.platform_id,
            "name": self.display_name,
            "connected": False,
            "mode": "csv_xlsx_import_only",
            "status": "Not Connected (Import Google Ads CSV/XLSX in Campaign Optimization)",
            "supported_sync": ["campaigns", "metrics"],
        }

    def fetch_campaigns(self, account_id: str) -> list[dict[str, Any]]:
        raise NotImplementedError("Live Google Ads API sync is not enabled in standalone mode.")


class MetaAdsConnector(AdPlatformConnector):
    platform_id = "meta_ads"
    display_name = "Meta Marketing API"

    def status(self) -> dict[str, Any]:
        return {
            "id": self.platform_id,
            "name": self.display_name,
            "connected": False,
            "mode": "csv_xlsx_import_only",
            "status": "Not Connected (Import Meta Ads CSV/XLSX in Campaign Optimization)",
            "supported_sync": ["campaigns", "insights"],
        }

    def fetch_campaigns(self, account_id: str) -> list[dict[str, Any]]:
        raise NotImplementedError("Live Meta Marketing API sync is not enabled in standalone mode.")


CONNECTOR_REGISTRY: dict[str, AdPlatformConnector] = {
    "google_ads": GoogleAdsConnector(),
    "meta_ads": MetaAdsConnector(),
}


def list_connector_statuses() -> list[dict[str, Any]]:
    return [connector.status() for connector in CONNECTOR_REGISTRY.values()]
