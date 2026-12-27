"""Small versioned JSON protocol for a ticketed dashboard connection."""
import asyncio
import json


def command(message):
    """Reject arbitrary input. The browser address and all process flags are fixed."""
    if not isinstance(message, str) or len(message) > 160:
        return None
    try:
        data = json.loads(message)
    except ValueError:
        return None
    if not isinstance(data, dict) or data.keys() != {"action", "revision"}:
        return None
    if type(data["revision"]) is not int or data["revision"] < 0:
        return None
    if data["action"] not in ("check", "firefox", "chromium", "call", "stop", "retry"):
        return None
    return data


async def control(ws, phone):
    """A disconnected view never owns or cancels an audio or browser session."""
    async def commands():
        async for message in ws:
            action = command(message)
            if action is None:
                await ws.close(1008)
                return
            phone.action(action["action"], action["revision"])

    async def updates():
        previous = None
        while True:
            current = json.dumps(phone.view(), separators=(",", ":"), allow_nan=False)
            if current != previous:
                await ws.send(current)
                previous = current
            await asyncio.sleep(0.1)

    tasks = (asyncio.create_task(updates()), asyncio.create_task(commands()))
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
