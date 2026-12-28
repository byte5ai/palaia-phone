"""Exercise the same HTTP and display paths used by the hub."""
import json
import socket
import urllib.request

from websockets.sync.client import connect

from phone.audio import RUNTIME, ready


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    request = urllib.request.Request("http://127.0.0.1:8000/mcp", data=body, headers={
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=3) as r:
        return json.load(r)["result"]


if __name__ == "__main__":
    if not ready() or [t["name"] for t in rpc("tools/list", {})["tools"]] != ["get_audio_health"]:
        raise SystemExit(1)
    with connect("ws://127.0.0.1:6080/websockify", proxy=None, open_timeout=2) as ws:
        ws.send("palaia.phone/v1")
        if json.loads(ws.recv(timeout=2))["v"] != 1:
            raise SystemExit(1)
    with socket.socket(socket.AF_UNIX) as display:
        display.settimeout(2)
        display.connect(str(RUNTIME / "screen"))
        if display.recv(12, socket.MSG_WAITALL)[:4] != b"RFB ":
            raise SystemExit(1)
    print('{"mcp":"ok","audio":"ok","screen":"ok"}')
