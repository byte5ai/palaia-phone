"""One ticketed dashboard transport. Phone controls and VNC use separate sessions."""
import asyncio
import logging

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from phone.audio import RUNTIME
from phone.control import control
from phone.controller import Controller

RFB_VERSION = b"RFB 003.008\n"


class Dashboard:
    def __init__(self, phone):
        self.phone = phone
        self.controls = 0

    def can_view(self, browser):
        return (self.controls > 0 and browser is not None
                and self.phone.browser is browser and browser.poll() is None)

    async def relay(self, ws):
        if ws.request.path != "/websockify":
            await ws.close(1008)
            return
        try:
            # noVNC waits for the server. A new control panel ignores a crossing
            # binary greeting. Only a viewer's reply should reach TigerVNC, which
            # counts abandoned handshakes as failed authentication attempts.
            browser = self.phone.browser
            if self.can_view(browser):
                await ws.send(RFB_VERSION)
            else:
                browser = None
            request = await asyncio.wait_for(ws.recv(), 10)
            if request == "palaia.phone/v1":
                self.controls += 1
                try:
                    await control(ws, self.phone)
                finally:
                    self.controls -= 1
            elif request == RFB_VERSION and self.can_view(browser):
                await self.vnc(ws, browser)
            else:
                await ws.close(1008)
        except ConnectionClosed:
            pass
        except (TimeoutError, OSError, asyncio.IncompleteReadError):
            await ws.close(1011)

    async def vnc(self, ws, browser):
        reader, writer = await asyncio.open_unix_connection(RUNTIME / "screen")

        async def watch_session():
            while self.can_view(browser):
                await asyncio.sleep(0.1)

        async def upstream():
            async for message in ws:
                if not isinstance(message, bytes):
                    return
                writer.write(message)
                await writer.drain()

        async def downstream():
            while data := await reader.read(65536):
                await ws.send(data)

        tasks = []
        try:
            # The viewer already saw our greeting. Verify the display matches
            # and forward the viewer's version before relaying the byte stream.
            version = await asyncio.wait_for(reader.readexactly(len(RFB_VERSION)), 3)
            if version != RFB_VERSION:
                await ws.close(1011)
                return
            if not self.can_view(browser):
                await ws.close(1008)
                return
            writer.write(version)
            await writer.drain()
            tasks = [asyncio.create_task(fn()) for fn in (upstream, downstream, watch_session)]
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            writer.close()
            await asyncio.gather(*tasks, return_exceptions=True)
            await writer.wait_closed()


async def main():
    logging.getLogger("websockets").setLevel(logging.CRITICAL)
    phone = Controller()
    dashboard = Dashboard(phone)
    # The hub's relay sends no Origin. Reject connections from browser pages.
    async with serve(dashboard.relay, "0.0.0.0", 6080, origins=[None], compression=None):
        await phone.run()


if __name__ == "__main__":
    asyncio.run(main())
