"""Start the bridge; SIGUSR1 opens pairing for a new tablet."""

import argparse
import asyncio
import logging
import signal
from pathlib import Path

from zwoosht.bridge import Bridge
from zwoosht.settings import Settings
from zwoosht.web import start

log = logging.getLogger("zwoosht")


async def serve(settings: Settings, port: int) -> None:
    task = asyncio.current_task()
    if task:
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, task.cancel)
    bridge = Bridge(settings)
    page = await start(bridge, port) if port else None
    try:
        await bridge.run()
    except asyncio.CancelledError:
        # asyncio.run ends the other tasks; the connection to the handlebar closes with them.
        log.info("stopping")
    finally:
        if page:
            await page.cleanup()


def main() -> None:
    parser = argparse.ArgumentParser(prog="zwoosht", description=__doc__)
    parser.add_argument("--settings", type=Path, help="JSON file that keeps what the page changes")
    parser.add_argument("--port", type=int, default=8772, help="port of the page; 0: no page")
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("bleak").setLevel(logging.WARNING)
    asyncio.run(serve(Settings(options.settings), options.port))


if __name__ == "__main__":
    main()
