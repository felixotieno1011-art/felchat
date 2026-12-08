from types import SimpleNamespace

from app.core.config import settings
from app.security import clientip


def fake_request(xff=None, host="10.0.0.1"):
    headers = {"x-forwarded-for": xff} if xff else {}
    return SimpleNamespace(headers=headers, client=SimpleNamespace(host=host))


def test_spoofed_leading_value_is_ignored(monkeypatch):
    monkeypatch.setattr(settings, "TRUSTED_PROXY_HOPS", 1)
    assert clientip.get_client_ip(fake_request("6.6.6.6, 203.0.113.9")) == "203.0.113.9"


def test_falls_back_without_header(monkeypatch):
    monkeypatch.setattr(settings, "TRUSTED_PROXY_HOPS", 1)
    assert clientip.get_client_ip(fake_request()) == "10.0.0.1"


def test_two_hops(monkeypatch):
    monkeypatch.setattr(settings, "TRUSTED_PROXY_HOPS", 2)
    assert clientip.get_client_ip(fake_request("6.6.6.6, 203.0.113.9, 172.16.0.2")) == "203.0.113.9"
