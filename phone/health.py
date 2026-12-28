"""Exercise the same HTTP and display paths used by the hub."""
import json
import socket
import urllib.request

from websockets.sync.client import connect

from phone.audio import RUNTIME, ready
from phone.screen import RFB_VERSION


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    request = urllib.request.Request("http://127.0.0.1:8000/mcp", data=body, headers={
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=3) as r:
        return json.load(r)["result"]


def check_display():
    # A banner-only probe counts as an unauthenticated attempt in TigerVNC.
    # Complete RFB 3.8 in shared mode without ever requesting a framebuffer.
    with socket.socket(socket.AF_UNIX) as display:
        display.settimeout(2)
        display.connect(str(RUNTIME / "screen"))
        with display.makefile("rb") as stream:
            version = stream.read(len(RFB_VERSION))
            if version != RFB_VERSION:
                raise RuntimeError("Unexpected display protocol")
            display.sendall(version)
            # Select the None type configured for the private Unix socket.
            count = stream.read(1)
            if not count or 1 not in stream.read(count[0]):
                raise RuntimeError("Unexpected display security negotiation")
            display.sendall(b"\x01")
            if stream.read(4) != bytes(4):
                raise RuntimeError("Display connection refused")
            display.sendall(b"\x01")  # ClientInit with the shared flag set.
            header = stream.read(24)
            if len(header) != 24 or not all(int.from_bytes(header[i:i+2], "big") for i in (0, 2)):
                raise RuntimeError("Invalid display dimensions")
            length = int.from_bytes(header[20:24], "big")
            if length > 4096 or len(stream.read(length)) != length:
                raise RuntimeError("Invalid display name")


def check_control():
    with connect("ws://127.0.0.1:6080/websockify", proxy=None, open_timeout=2) as ws:
        ws.send("palaia.phone/v1")
        frame = ws.recv(timeout=2)
        if frame == RFB_VERSION:
            frame = ws.recv(timeout=2)
        if json.loads(frame)["v"] != 1:
            raise RuntimeError("Unexpected control protocol")


if __name__ == "__main__":
    if not ready() or [t["name"] for t in rpc("tools/list", {})["tools"]] != ["get_audio_health"]:
        raise SystemExit(1)
    check_control()
    check_display()
    print('{"mcp":"ok","audio":"ok","screen":"ok"}')
