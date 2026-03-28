"""Splunk integration layer: models, REST client, and HEC writer."""

from src.splunk.client import SplunkClient
from src.splunk.hec import HECWriter
from src.splunk.models import (
    Action,
    AlertMetadata,
    AlertPayload,
    Finding,
    ModuleResult,
)

__all__ = [
    "Action",
    "AlertMetadata",
    "AlertPayload",
    "Finding",
    "ModuleResult",
    "SplunkClient",
    "HECWriter",
]
