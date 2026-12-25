"""A client may send null for a value it does not have.

The page sends `person_id: null` to unassign a device, and both SDKs send
`metadata: null` with every session opened without metadata. Since 0.151 FastAPI
validates that null instead of reading it as "omitted", so a parameter that
defaults to None has to say so in its type, or the request is refused.
"""
import inspect
import typing

from fastapi.params import Body, Param
from fastapi.testclient import TestClient

from wavr.app import create_app
from wavr.camera_store import CameraStore
from wavr.fusion import FusionEngine
from wavr.hub import Hub
from wavr.storage import Storage

LOCAL = {"X-Wavr-Local": "1"}


def _app(monkeypatch, tmp_path):
    monkeypatch.setenv("WAVR_MULTIDEVICE", "1")
    monkeypatch.setenv("WAVR_DB", str(tmp_path / "wavr.db"))
    return create_app(sources=[], storage=Storage(":memory:"), hub=Hub(),
                      fusion=FusionEngine(), camera_store=CameraStore(":memory:"),
                      health_resolvers={})


def test_a_session_opens_when_the_sdk_sends_null_metadata(monkeypatch, tmp_path):
    with TestClient(_app(monkeypatch, tmp_path)) as c:
        r = c.post("/api/experience/sessions", headers=LOCAL,
                   json={"experience_id": "demo", "room": "", "metadata": None})
        assert r.status_code == 200, r.text


def test_every_parameter_that_defaults_to_none_accepts_null(
        monkeypatch, tmp_path, served_routes):
    checked, refused = 0, []
    for route in served_routes(_app(monkeypatch, tmp_path)):
        if not inspect.isroutine(route.endpoint):
            continue             # a mounted ASGI object declares no parameters
        hints = typing.get_type_hints(route.endpoint)
        for name, p in inspect.signature(route.endpoint).parameters.items():
            if not isinstance(p.default, (Param, Body)) or p.default.default is not None:
                continue
            checked += 1
            kind = hints.get(name, typing.Any)
            if kind is not typing.Any and type(None) not in typing.get_args(kind):
                refused.append(f"{route.path} {name}")
    assert checked > 10      # the walk really reached the routes
    assert refused == []
