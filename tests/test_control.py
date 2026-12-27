import asyncio
import json
import unittest
from unittest.mock import patch

from phone.control import command, control
from phone.controller import Controller


class Channel:
    def __init__(self):
        self.sent = asyncio.Queue()
        self.received = asyncio.Queue()
        self.closed = None

    async def close(self, code):
        self.closed = code

    async def send(self, message):
        self.sent.put_nowait(json.loads(message))

    async def __aiter__(self):
        while (message := await self.received.get()) is not None:
            yield message


class ControlTests(unittest.IsolatedAsyncioTestCase):
    def test_strict_commands(self):
        for message in (b"{}", "", "[]", "false", "null", "0", "{", " " * 200,
                        '{"action":"call","revision":true}', '{"action":"call","revision":-1}',
                        '{"action":"firefox","revision":0,"url":"custom"}',
                        '{"action":"launch","revision":0}', '{"action":[],"revision":0}'):
            self.assertIsNone(command(message))

    async def test_invalid_frame_closes_only_its_view(self):
        channel = Channel()
        phone = Controller()
        channel.received.put_nowait("invalid")
        await asyncio.wait_for(control(channel, phone), 2)
        self.assertEqual(channel.closed, 1008)
        self.assertEqual(phone.scene, "first")

    async def test_multiple_views_see_one_preflight(self):
        a, b = Channel(), Channel()
        phone = Controller()
        with patch("phone.controller.check.check", return_value="OK") as check:
            tasks = [asyncio.create_task(control(ws, phone)) for ws in (a, b)]
            try:
                for ws in (a, b):
                    first = await asyncio.wait_for(ws.sent.get(), 2)
                    self.assertEqual(first["actions"], ["check"])
                    self.assertEqual(first["v"], 1)
                for ws in (a, b):
                    ws.received.put_nowait('{"action":"check","revision":0}')
                await asyncio.wait_for(a.sent.get(), 2)
                a.received.put_nowait(None)
                await asyncio.wait_for(tasks[0], 2)
                async with asyncio.timeout(2):
                    while phone.scene != "login":
                        await asyncio.sleep(0.01)
                        phone.tick()
                    while (state := await b.sent.get())["scene"] != "login":
                        pass
                self.assertIn("firefox", state["actions"])
                check.assert_called_once()
            finally:
                for ws in (a, b):
                    ws.received.put_nowait(None)
                await asyncio.gather(*tasks)
