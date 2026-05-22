# conftest.py - Globalna konfiguracija za pytest.

import pytest
import os
from unittest.mock import MagicMock, patch


os.environ.setdefault("REDIS_HOST", "localhost")
os.environ.setdefault("REDIS_PORT", "6379")
os.environ.setdefault("REDIS_PASSWORD", "")


@pytest.fixture(autouse=True)
def reset_env(monkeypatch):
    monkeypatch.setenv("REDIS_HOST", os.getenv("REDIS_HOST", "localhost"))
    monkeypatch.setenv("REDIS_PORT", os.getenv("REDIS_PORT", "6379"))
    monkeypatch.setenv("REDIS_PASSWORD", os.getenv("REDIS_PASSWORD", ""))
