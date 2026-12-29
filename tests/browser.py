"""Check an actual window under the supervisor constraints, without login."""
import json
import subprocess as sp
import sys
import tempfile
from pathlib import Path
import time

from phone.audio import endpoint


def window(browser, module=None):
    with tempfile.TemporaryDirectory() as profile:
        args = (["--user-data-dir=" + profile, "--no-first-run"] if browser == "chromium"
                else ["--no-remote", "--profile", profile])
        url = "about:blank"
        if module:
            page = Path(profile, "test.html")
            page.write_text('<!doctype html><meta charset="UTF-8"><body><script type="module">' +
                            module + '</script>')
            url = page.as_uri()
        with sp.Popen([browser, *args, url], env=endpoint(True),
                      stdout=sp.DEVNULL, stderr=sp.DEVNULL) as process:
            try:
                for _ in range(60):
                    if process.poll() is not None:
                        return False
                    tree = sp.check_output(["xwininfo", "-root", "-tree"], text=True)
                    if module:
                        if "Phone UI passed" in tree:
                            return True
                        if "Phone UI failed" in tree:
                            return False
                    elif browser.split("-")[0] in tree.lower():
                        time.sleep(1)
                        return process.poll() is None
                    time.sleep(0.25)
                return False
            finally:
                process.terminate()
                try:
                    process.wait(5)
                except sp.TimeoutExpired:
                    process.kill()


if __name__ == "__main__":
    # Fails if the image user cannot reach the policy, which Firefox would not report.
    json.loads(Path("/etc/firefox/policies/policies.json").read_text())
    results = {name: window(name) for name in ("chromium", "firefox-esr")}
    print("Visible browser windows:", results)
    if not any(results.values()):
        raise SystemExit("No browser window under supervisor restrictions")
    script = sys.stdin.read()
    if not script or not window("firefox-esr", script):
        raise SystemExit("Native Phone controls failed the offline Firefox flow")
    print("Native Phone controls passed in Firefox")
