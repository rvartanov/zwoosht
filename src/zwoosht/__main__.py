"""Start the bridge; SIGUSR1 opens pairing for a new tablet."""

import argparse
import asyncio
import logging
import signal
import sys
from pathlib import Path

from zwoosht.bridge import Bridge
from zwoosht.profiles import PROFILES, Profiles, load

log = logging.getLogger("zwoosht")


async def serve(profiles: Profiles) -> None:
    task = asyncio.current_task()
    if task:
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, task.cancel)
    try:
        await Bridge(profiles).run()
    except asyncio.CancelledError:
        # asyncio.run ends the other tasks; the connection to the handlebar closes with them.
        log.info("stopping")


def main() -> None:
    parser = argparse.ArgumentParser(prog="zwoosht", description=__doc__)
    parser.add_argument("--profiles", type=Path, help="TOML file with changes to the profiles")
    path = parser.parse_args().profiles
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    logging.getLogger("bleak").setLevel(logging.WARNING)
    try:
        profiles = load(path) if path else PROFILES
    except (OSError, ValueError) as problem:
        sys.exit(f"zwoosht: {problem}")
    asyncio.run(serve(profiles))


if __name__ == "__main__":
    main()
