"""Start and supervise the private desktop. No host paths or audio devices."""
import os
import signal
import subprocess as sp
import sys
import time
from contextlib import ExitStack

from phone.audio import RUNTIME, bridge, wait_for


def start(stack, *cmd):
    process = sp.Popen(cmd, stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    def stop():
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except sp.TimeoutExpired:
                process.kill()
                process.wait()
    stack.callback(stop)
    return process


def main():
    if os.getuid() == 0:
        raise RuntimeError("run as the image user")
    os.umask(0o077)
    for folder in (RUNTIME, RUNTIME.parent / "home", RUNTIME.parent / "phone-firefox"):
        folder.mkdir(mode=0o700, exist_ok=True)
    with ExitStack() as stack:
        services = [start(stack, name) for name in ("pipewire", "wireplumber", "pipewire-pulse")]
        stack.enter_context(bridge())
        services.append(start(stack, "Xtigervnc", ":1", "-geometry", "1280x800", "-depth", "24",
                              "-nolisten", "tcp", "-rfbport", "-1", "-rfbunixpath",
                              str(RUNTIME / "screen"), "-SecurityTypes", "None", "-AlwaysShared",
                              "-AcceptCutText=0", "-SendCutText=0"))
        wait_for(lambda: (RUNTIME / "screen").is_socket() and
                 sp.run(["xdpyinfo"], stdout=sp.DEVNULL, stderr=sp.DEVNULL).returncode == 0)
        services.append(start(stack, "openbox"))
        for component in ("phone.desktop", "phone.screen"):
            services.append(start(stack, sys.executable, "-m", component))
        services.append(start(stack, sys.executable, "server.py", "--http"))
        while True:
            for process in services:
                if process.poll() is not None:
                    raise RuntimeError(f"component stopped: {process.args[:3]}")
            time.sleep(0.5)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    main()
