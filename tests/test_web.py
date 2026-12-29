"""The page and its changes, over a real socket."""

import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from pathlib import Path

from aiohttp import ClientSession, web

from zwoosht.bridge import Bridge
from zwoosht.profiles import BUTTONS, KEYS, MEDIA, MYWHOOSH
from zwoosht.web import make_app


def with_page(check: Callable[[ClientSession, Bridge], Awaitable[None]]) -> None:
    async def run() -> None:
        bridge = Bridge()
        runner = web.AppRunner(make_app(bridge), shutdown_timeout=0.1)
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", 0).start()
        port = runner.addresses[0][1]
        async with ClientSession(f"http://127.0.0.1:{port}") as page:
            await check(page, bridge)
        await runner.cleanup()

    asyncio.run(asyncio.wait_for(run(), 10))


async def next_state(lines: object) -> dict[str, object]:
    async for line in lines:  # type: ignore[attr-defined]
        if line.startswith(b"data: "):
            return dict(json.loads(line[6:]))
    raise AssertionError("the stream ended")


def test_the_page_and_its_files() -> None:
    async def check(page: ClientSession, _bridge: Bridge) -> None:
        for path, kind in (("/", "html"), ("/app.js", "javascript"), ("/ds/base.css", "css")):
            async with page.get(path) as answer:
                assert answer.status == 200
                assert kind in answer.headers["Content-Type"]
                assert "script-src 'self'" in answer.headers["Content-Security-Policy"]
        for path in ("/nothing", "/../bridge.py", "/%2e%2e/bridge.py"):
            async with page.get(path) as answer:
                assert answer.status == 404

    with_page(check)


def test_a_press_and_a_change_reach_an_open_page() -> None:
    async def check(page: ClientSession, bridge: Bridge) -> None:
        async with page.get("/api/events") as events:
            assert (await next_state(events.content))["pressed"] == []
            bridge.button("y", True)
            assert (await next_state(events.content))["pressed"] == ["y"]
            bridge.button("y", False)
            await next_state(events.content)
            change = {"profile": "media", "buttons": {"y": "media next"}}
            async with page.post("/api/buttons", json=change) as answer:
                assert answer.status == 200
            state = await next_state(events.content)
            assert state["buttons"]["media"]["y"] == "media next"  # type: ignore[index]

    with_page(check)


def test_another_site_cannot_change_anything() -> None:
    async def check(page: ClientSession, bridge: Bridge) -> None:
        change = {"choice": "mywhoosh"}
        for headers in ({"Origin": "https://example.test"}, {"Sec-Fetch-Site": "cross-site"}):
            async with page.post("/api/profile", json=change, headers=headers) as answer:
                assert answer.status == 403
        async with page.post("/api/profile", data=json.dumps(change)) as answer:
            assert answer.status == 403
        assert bridge.settings.choice == "auto"

    with_page(check)


def test_mistakes_get_a_clear_answer() -> None:
    async def check(page: ClientSession, _bridge: Bridge) -> None:
        for path, change, status in (
            ("profile", {"choice": "other"}, 400),
            ("link", {"on": "yes"}, 400),
            ("buttons", ["y"], 400),
            ("pair", {}, 409),  # no Bluetooth here
        ):
            async with page.post(f"/api/{path}", json=change) as answer:
                assert answer.status == status

    with_page(check)


def test_every_name_on_the_page_is_in_both_languages() -> None:
    static = Path(__file__).parent.parent / "src" / "zwoosht" / "static"
    nl, en = (json.loads((static / f"{code}.json").read_text()) for code in ("nl", "en"))
    assert set(nl) == set(en)
    used = set(
        re.findall(r'data-i18n(?:-aria-label)?="([^"]+)"', (static / "index.html").read_text())
    )
    used |= {f"button.{name}" for name in BUTTONS}
    used |= {f"action.{name}" for name in (*MYWHOOSH, "none", "switch")}
    used |= {f"action.media.{name}" for name in MEDIA}
    used |= {f"action.key.{name}" for name in KEYS if len(name) > 1}
    assert used <= set(nl)
