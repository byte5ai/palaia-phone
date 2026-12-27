"""Relay only palaia's server-side WebSocket to the private RFB socket."""
import asyncio
import logging

from websockets.asyncio.server import serve

from phone.audio import RUNTIME


async def relay(ws):
    if ws.request.path != "/websockify":
        await ws.close(1008)
        return
    reader, writer = await asyncio.open_unix_connection(RUNTIME / "screen")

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
        writer.close()


async def main():
    logging.getLogger("websockets").setLevel(logging.CRITICAL)
    # The hub's relay sends no Origin. Reject connections from browser pages.
    async with serve(relay, "0.0.0.0", 6080, origins=[None], compression=None):
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
