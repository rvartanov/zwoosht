"""MyWhoosh on both connections, over a real socket."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from functools import partial

from zwoosht.bridge import Bridge

INFO = b"\x04\x01\x08mywhoosh\x035.9\x03\x01\x02\x18"

type Pair = tuple[asyncio.StreamReader, asyncio.StreamWriter]


def with_bridge(check: Callable[[Bridge, Pair, Pair], Awaitable[None]]) -> None:
    async def run() -> None:
        bridge = Bridge()
        servers, pairs = [], []
        for clients, name in ((bridge.obc, "obc"), (bridge.link, "link")):
            server = await asyncio.start_server(
                partial(bridge.client, clients, name), "127.0.0.1", 0
            )
            servers.append(server)
            pairs.append(await asyncio.open_connection(*server.sockets[0].getsockname()))
            while not clients:
                await asyncio.sleep(0.01)
        await check(bridge, pairs[0], pairs[1])
        for _, writer in pairs:
            writer.close()
        while bridge.obc or bridge.link:
            await asyncio.sleep(0.01)
        for server in servers:
            server.close()

    asyncio.run(asyncio.wait_for(run(), 10))


def test_app_info_may_come_in_parts_and_heartbeats_are_ignored() -> None:
    async def check(bridge: Bridge, main: Pair, _link: Pair) -> None:
        main[1].write(b"\x00")
        await asyncio.sleep(0.05)
        main[1].write(INFO[:7])
        await asyncio.sleep(0.05)
        assert bridge.ids is None
        main[1].write(INFO[7:])
        while bridge.ids is None:
            await asyncio.sleep(0.01)
        assert bridge.ids == [1, 2, 0x18]

    with_bridge(check)


def test_each_action_goes_one_way() -> None:
    async def check(bridge: Bridge, main: Pair, link: Pair) -> None:
        for button in ("shift_up_r", "left", "y"):
            bridge.button(button, True)
            bridge.button(button, False)
        assert await main[0].readexactly(12) == bytes.fromhex("010101 010100 011801 011800")
        assert b'"CameraAngle": "1"' in await link[0].readline()

    with_bridge(check)


def test_the_stream_about_riders_is_never_logged() -> None:
    records: list[str] = []

    class Keep(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record.getMessage())

    handler = Keep()
    logging.getLogger("zwoosht").addHandler(handler)
    logging.getLogger("zwoosht").setLevel(logging.INFO)

    async def check(_bridge: Bridge, _main: Pair, link: Pair) -> None:
        link[1].write(b"rider-a")
        await asyncio.sleep(0.05)

    try:
        with_bridge(check)
    finally:
        logging.getLogger("zwoosht").removeHandler(handler)
    assert records
    assert not any("rider-a" in line or b"rider-a".hex() in line for line in records)


def test_a_release_ends_what_the_press_began() -> None:
    bridge = Bridge()
    bridge.button("y", True)
    assert bridge.down == {"y": "media play"}
    bridge.link.clear()
    bridge.button("y", False)
    assert bridge.down == {}


def test_a_button_switches_the_profile_and_back() -> None:
    bridge = Bridge()
    bridge.settings.map("media", {"z": "switch"})
    bridge.settings.map("mywhoosh", {"z": "switch"})
    assert bridge.profile() == "media"
    for profile, choice in (("mywhoosh", "mywhoosh"), ("media", "auto")):
        bridge.button("z", True)
        bridge.button("z", False)
        assert (bridge.profile(), bridge.settings.choice) == (profile, choice)


def test_link_off_ends_its_connection_and_leaves_the_main_one() -> None:
    async def check(bridge: Bridge, _main: Pair, link: Pair) -> None:
        bridge.link_server = await asyncio.start_server(
            partial(bridge.client, bridge.link, "link"), "127.0.0.1", 0
        )
        await bridge.set_link(False)
        assert await link[0].read() == b""
        assert bridge.obc and bridge.link_server is None

    with_bridge(check)
