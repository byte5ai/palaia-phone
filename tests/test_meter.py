"""Controlled packet loss and audio changes without opening a socket."""
import struct
import threading
import unittest
from unittest.mock import patch

from phone import local_sip


class MeterTest(unittest.TestCase):
    def run_meter(self, accept=lambda n: True, silence=False, repeat=False, pause=False, cancel=None):
        self.now = 0
        self.seq = -1
        self.peer = (local_sip.LOOPBACK, 4000)
        self.accept = accept
        self.silence = silence
        self.repeat = repeat

        def state():
            return dict(paths_ready=True, ambiguous=False, browser_microphone=1, browser_playback=1,
                        sip_microphone=1, sip_playback=1, muted_device=False,
                        inactive_streams=int(pause and self.now >= 2))

        with patch.object(local_sip, "time", self), patch.object(local_sip, "status", state):
            return local_sip.live_media(self, self.peer[1], cancel=cancel)

    def test_cancel_is_scoped_to_the_current_call(self):
        cancel = threading.Event()
        cancel.set()
        self.assertEqual(self.run_meter(cancel=cancel), "Stopped")
        self.assertEqual(self.seq, -1)
        self.assertIn("500 of 500", self.run_meter())

    def test_click_is_not_a_response(self):
        with self.assertRaisesRegex(local_sip.ProbeError, "shorter"):
            self.run_meter(silence=lambda n: n != 0)
        self.assertIn("5 of 500", self.run_meter(silence=lambda n: n >= 5))

    def monotonic(self):
        return self.now

    def sleep(self, duration):
        self.now += duration

    def setblocking(self, flag):
        self.assertFalse(flag)

    def sendto(self, data, peer):
        self.seq += 1
        self.pending = self.accept(self.seq)

    def recvfrom(self, size):
        if not self.pending:
            raise BlockingIOError
        self.pending = False
        header = struct.pack("!BBHII", 128, 0, 0 if self.repeat else self.seq, self.seq * 160, 1)
        silent = self.silence(self.seq) if callable(self.silence) else self.silence
        return header + (b"\xff" if silent else b"\x1f") * 160, self.peer

    def test_dropout_aborts_before_end_even_if_enough_packets_would_remain(self):
        for accept in (lambda n: n == 0, lambda n: not 30 <= n < 80):
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                self.run_meter(accept)
            self.assertLess(self.now, 2)

    def test_repeated_packet_does_not_keep_call_alive(self):
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            self.run_meter(repeat=True)

    def test_distributed_packet_loss_boundary(self):
        self.assertIn("450 of 450", self.run_meter(lambda n: n % 10 != 0))
        with self.assertRaisesRegex(RuntimeError, "449/500"):
            self.run_meter(lambda n: n % 10 != 0 and n != 1)

    def test_silence_is_distinct_from_packet_loss(self):
        with self.assertRaisesRegex(RuntimeError, "No return signal"):
            self.run_meter(silence=True)

    def test_paused_stream_ends_running_probe(self):
        with self.assertRaisesRegex(RuntimeError, "resume Voice"):
            self.run_meter(pause=True)
        self.assertLess(self.now, 3)
