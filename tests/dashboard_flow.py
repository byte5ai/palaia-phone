"""Use the container's existing relay and a real audio preflight, without login."""
import json
from contextlib import contextmanager

from websockets.exceptions import ConnectionClosedError
from websockets.sync.client import connect

from phone import audio, check
from phone.health import check_display

ENDPOINT = "ws://127.0.0.1:6080/websockify"


@contextmanager
def dashboard():
    with connect(ENDPOINT, proxy=None, open_timeout=2) as ws:
        ws.send("palaia.phone/v1")
        yield ws


def state(ws):
    frame = ws.recv(timeout=20)
    assert isinstance(frame, str)
    message = json.loads(frame)
    assert message["v"] == 1
    assert len(message["levels"]) == 2
    assert all(len(row) == 100 for row in message["levels"])
    return message


def expect_refusal(request):
    with connect(ENDPOINT, proxy=None, open_timeout=2) as ws:
        ws.send(request)
        try:
            ws.recv(timeout=2)
        except ConnectionClosedError as exc:
            assert exc.rcvd and exc.rcvd.code == 1008
        else:
            raise AssertionError("Unexpected display access")


# Repeated health checks must leave the display available to the first viewer.
for _ in range(7):
    check_display()

audio.wait_for(check.idle)
expect_refusal(b"RFB 003.008\n")
with dashboard() as first, dashboard() as second:
    initial = state(first)
    assert state(second) == initial
    assert initial["actions"] == ["check"] and not initial["browser"]
    expect_refusal("palaia.phone/browser/v1")
    first.send(json.dumps(dict(action="check", revision=initial["revision"])))
    assert state(second)["scene"] == "checking"

with dashboard() as reconnect:
    current = state(reconnect)
    while current["scene"] in ("checking", "out", "in", "sip"):
        current = state(reconnect)
    assert current["scene"] == "login", current["scene"]
    assert current["routes"] == ["checked", "checked"]
    assert "firefox" in current["actions"] and not current["browser"]

    # The test container has no network. Only a running browser may be viewed.
    reconnect.send(json.dumps(dict(action="firefox", revision=current["revision"])))
    assert state(reconnect)["browser"]
    with connect(ENDPOINT, proxy=None, open_timeout=2) as viewer:
        viewer.send("palaia.phone/browser/v1")
        # A WebSocket frame may contain only part of an RFB message.
        pending = bytearray()

        def read(size):
            while len(pending) < size:
                pending.extend(viewer.recv(timeout=3))
            result = bytes(pending[:size])
            del pending[:size]
            return result

        banner = read(12)
        assert banner == b"RFB 003.008\n", banner
        viewer.send(banner)
        assert 1 in read(read(1)[0])
        viewer.send(b"\x01")
        assert read(4) == bytes(4)
        viewer.send(b"\x01")
        assert read(4) == b"\x05\x00\x03\x20"  # 1280 by 800
    with dashboard() as another:
        assert state(another)["browser"]

print("Native controls survived reconnect and browser viewer disconnect.")
