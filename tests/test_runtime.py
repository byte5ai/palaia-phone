"""Start order of the private session."""
import socket
import tempfile
import threading
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from phone import runtime


class StartAudioTests(unittest.TestCase):
    def test_clients_start_only_once_pipewire_answers(self):
        with tempfile.TemporaryDirectory() as folder, socket.socket(socket.AF_UNIX) as server:
            path = Path(folder, "pipewire-0")
            started = []

            def listen():
                time.sleep(0.2)
                server.bind(str(path))
                time.sleep(0.2)
                started.append("answers")
                server.listen()

            def start(_, name):
                started.append(name)
                if name == "pipewire":
                    threading.Thread(target=listen).start()

            with patch.object(runtime, "RUNTIME", Path(folder)), \
                    patch.object(runtime, "start", side_effect=start), ExitStack() as stack:
                runtime.start_audio(stack)
            self.assertEqual(started, ["pipewire", "answers", "wireplumber", "pipewire-pulse"])
