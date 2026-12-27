"""Check an actual window under the supervisor constraints, without login."""
import subprocess as sp
import tempfile
import time

from phone.audio import endpoint


def window(browser):
    with tempfile.TemporaryDirectory() as profile:
        args = (["--user-data-dir=" + profile, "--no-first-run"] if browser == "chromium"
                else ["--no-remote", "--profile", profile])
        with sp.Popen([browser, *args, "about:blank"], env=endpoint(True),
                      stdout=sp.DEVNULL, stderr=sp.DEVNULL) as process:
            try:
                for _ in range(60):
                    if process.poll() is not None:
                        return False
                    tree = sp.check_output(["xwininfo", "-root", "-tree"], text=True)
                    if browser.split("-")[0] in tree.lower():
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
    results = {name: window(name) for name in ("chromium", "firefox-esr")}
    print("Visible browser windows:", results)
    if not any(results.values()):
        raise SystemExit("No browser window under supervisor restrictions")
