"""One ticketed dashboard transport. Phone controls and VNC use separate sessions."""
import asyncio
import logging
from contextlib import contextmanager

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from phone.audio import RUNTIME
from phone.control import control
from phone.controller import Controller


class Dashboard:
    def __init__(self, phone):
        self.phone = phone
        self.controls = self.viewers = 0
        self.legacy = None
        self.dark = self.details = False
        self.chat_browser = None

    def sync_legacy(self):
        # Only old dashboards need the Tk view. Never draw it over the native
        # dashboard's ChatGPT window or start it for a health check.
        if self.viewers and not self.controls:
            if self.legacy is None:
                import tkinter as tk
                from phone.desktop import Desktop
                self.legacy = Desktop(tk.Tk(), self.phone, dark=self.dark, expanded=self.details)
                if self.chat_browser is not None and self.chat_browser is self.phone.browser:
                    self.legacy.show_chat()
                self.legacy.render()
        elif self.legacy is not None:
            # Keep presentation choices only for this container lifetime.
            self.dark = self.legacy.panel.dark
            self.details = self.legacy.panel.expanded
            self.chat_browser = self.phone.browser if self.legacy.in_chat else None
            self.legacy.window.destroy()
            self.legacy = None

    @contextmanager
    def session(self, native):
        if native:
            self.controls += 1
        else:
            self.viewers += 1
        try:
            self.sync_legacy()
            yield
        finally:
            if native:
                self.controls -= 1
            else:
                self.viewers -= 1
            self.sync_legacy()

    async def display(self):
        while True:
            if self.legacy is not None:
                self.legacy.render()
                self.legacy.window.update()
            await asyncio.sleep(0.05)

    async def relay(self, ws):
        if ws.request.path != "/websockify":
            await ws.close(1008)
            return
        try:
            await self.connect(ws)
        except ConnectionClosed:
            pass
        except (TimeoutError, OSError, asyncio.IncompleteReadError):
            await ws.close(1011)

    async def connect(self, ws):
        # Phone speaks first. RFB clients wait for a server banner. The first
        # client frame selects the protocol even if a banner crossed it in flight.
        try:
            first = await asyncio.wait_for(ws.recv(), 0.3)
        except TimeoutError:
            reader, writer = await asyncio.open_unix_connection(RUNTIME / "screen")
            try:
                await ws.send(await asyncio.wait_for(reader.readexactly(12), 3))
                first = await asyncio.wait_for(ws.recv(), 10)
                if isinstance(first, bytes):
                    with self.session(native=False):
                        writer.write(first)
                        await writer.drain()
                        await self.vnc(ws, reader, writer)
                    return
            finally:
                writer.close()
                await writer.wait_closed()
        if first == "palaia.phone/v1":
            with self.session(native=True):
                await control(ws, self.phone)
        else:
            await ws.close(1008)

    async def vnc(self, ws, reader, writer):
        async def upstream():
            async for message in ws:
                if not isinstance(message, bytes):
                    return
                writer.write(message)
                await writer.drain()

        async def downstream():
            while data := await reader.read(65536):
                await ws.send(data)

        tasks = [asyncio.create_task(fn()) for fn in (upstream, downstream)]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


async def main():
    logging.getLogger("websockets").setLevel(logging.CRITICAL)
    phone = Controller()
    dashboard = Dashboard(phone)
    # The hub's relay sends no Origin. Reject connections from browser pages.
    async with serve(dashboard.relay, "0.0.0.0", 6080, origins=[None], compression=None):
        await asyncio.gather(phone.run(), dashboard.display())


if __name__ == "__main__":
    asyncio.run(main())
