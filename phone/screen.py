"""One ticketed dashboard transport. Phone controls and VNC use separate sessions."""
import asyncio
import logging

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from phone.audio import RUNTIME
from phone.control import control
from phone.controller import Controller


class Dashboard:
    def __init__(self, phone):
        self.phone = phone
        self.controls = 0

    async def relay(self, ws):
        if ws.request.path != "/websockify":
            await ws.close(1008)
            return
        try:
            request = await asyncio.wait_for(ws.recv(), 10)
            if request == "palaia.phone/v1":
                self.controls += 1
                try:
                    await control(ws, self.phone)
                finally:
                    self.controls -= 1
            elif request == "palaia.phone/browser/v1" and self.controls and self.phone.browser:
                await self.vnc(ws, self.phone.browser)
            else:
                await ws.close(1008)
        except ConnectionClosed:
            pass
        except (TimeoutError, OSError, asyncio.IncompleteReadError):
            await ws.close(1011)

    async def vnc(self, ws, browser):
        # A viewer can only follow the browser that was running when it connected.
        if browser.poll() is not None:
            await ws.close(1008)
            return
        reader, writer = await asyncio.open_unix_connection(RUNTIME / "screen")

        async def watch_session():
            while self.controls and self.phone.browser is browser and browser.poll() is None:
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

        tasks = [asyncio.create_task(fn()) for fn in (upstream, downstream, watch_session)]
        try:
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
