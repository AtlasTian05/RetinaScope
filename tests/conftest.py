"""Hermetic defaults: no shell credentials, production paths or external network."""

import os
import socket

import pytest

from backend.app.config import Settings


def pytest_configure(config):
    config._retina_env = dict(os.environ)
    fields = {name.upper() for name in Settings.model_fields}
    for name in list(os.environ):
        if name.startswith(("RETINASCOPE_", "DEEPSEEK_", "EMBEDDING_")) or name.upper() in fields:
            os.environ.pop(name)
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        LANGSMITH_TRACING="false",
        LANGCHAIN_TRACING_V2="false",
        ANONYMIZED_TELEMETRY="False",
    )


def pytest_unconfigure(config):
    original = getattr(config, "_retina_env", None)
    if original is not None:
        os.environ.clear()
        os.environ.update(original)


@pytest.fixture(autouse=True)
def no_external_network(monkeypatch):
    original = socket.getaddrinfo

    def local_only(host, *args, **kwargs):
        if host not in (None, "localhost", "127.0.0.1", "::1", b"localhost", b"127.0.0.1", b"::1"):
            raise RuntimeError("External network is disabled during tests")
        return original(host, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", local_only)
