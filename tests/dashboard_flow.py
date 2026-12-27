"""Use the container's existing relay and a real audio preflight, without login."""
import json
from contextlib import contextmanager

from websockets.sync.client import connect

ENDPOINT = "ws://127.0.0.1:6080/websockify"


@contextmanager
def dashboard():
    with connect(ENDPOINT, proxy=None, open_timeout=2) as ws:
        ws.send("palaia.phone/v1")
        yield ws


def state(ws):
    frame = ws.recv(timeout=20)
    if isinstance(frame, bytes):
        assert frame.startswith(b"RFB ")
        frame = ws.recv(timeout=20)
    message = json.loads(frame)
    assert message["v"] == 1
    assert len(message["levels"]) == 2
    assert all(len(row) == 100 for row in message["levels"])
    return message


with dashboard() as first, dashboard() as second:
    initial = state(first)
    assert state(second) == initial
    assert initial["actions"] == ["check"] and not initial["browser"]
    first.send(json.dumps(dict(action="check", revision=initial["revision"])))
    assert state(second)["scene"] == "checking"

with dashboard() as reconnect:
    current = state(reconnect)
    while current["scene"] in ("checking", "out", "in", "sip"):
        current = state(reconnect)
    assert current["scene"] == "login", current["scene"]
    assert current["routes"] == ["checked", "checked"]
    assert "firefox" in current["actions"] and not current["browser"]

print("Two dashboard connections shared one offline audio and SIP check across reconnect.")
