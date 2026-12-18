"""Picks the data provider once, based on DATA_MODE in .env.

Routes get it with `provider: DataProvider = Depends(get_provider)`.
Using Depends (instead of importing the object) lets tests swap in a fake provider.
"""
from .. import config
from .base import DataProvider
from .mock_provider import MockProvider
from .swiggy_mcp_provider import SwiggyMCPProvider

# "live" and "replay" share one provider: replay just never calls Swiggy.
_provider: DataProvider = MockProvider() if config.DATA_MODE == "mock" else SwiggyMCPProvider(mode=config.DATA_MODE)


def get_provider() -> DataProvider:
    return _provider
