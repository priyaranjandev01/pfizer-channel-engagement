"""Tests never contact hosted extraction; individual cases inject their fake model."""
import pytest

import agent.extraction as extraction


@pytest.fixture(autouse=True)
def no_live_extraction(monkeypatch):
    def unavailable():
        raise ValueError("No real hosted model in tests")
    monkeypatch.setattr(extraction, "get_extraction_llm", unavailable)
