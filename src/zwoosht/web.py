"""The settings page. No sign-in: only a reverse proxy on a private network may reach it."""

import asyncio
import json
import logging
import mimetypes
from collections.abc import Awaitable, Callable
from importlib.resources import files
from importlib.resources.abc import Traversable
from urllib.parse import urlsplit

from aiohttp import web

from zwoosht.bridge import Bridge
from zwoosht.profiles import KEYS, MEDIA, MYWHOOSH, PROFILES
from zwoosht.settings import full

log = logging.getLogger(__name__)

HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data:; connect-src 'self'; manifest-src 'self'; base-uri 'none'; "
    "form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-cache",
}
type Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]


@web.middleware
async def guard(request: web.Request, handler: Handler) -> web.StreamResponse:
    """A change comes from the page itself, never from another site in the same browser."""
    if request.method not in ("GET", "HEAD"):
        origin = request.headers.get("Origin")
        if (
            request.content_type != "application/json"
            or request.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin"
            or (origin is not None and urlsplit(origin).netloc != request.host)
        ):
            raise web.HTTPForbidden(text="only from the page itself")
    return await handler(request)


async def add_headers(_request: web.Request, response: web.StreamResponse) -> None:
    response.headers.update(HEADERS)


def static_files(folder: Traversable, prefix: str = "") -> dict[str, bytes]:
    """Read once: the program may run from one zip file."""
    found: dict[str, bytes] = {}
    for item in folder.iterdir():
        if item.is_dir():
            found |= static_files(item, f"{prefix}{item.name}/")
        else:
            found[prefix + item.name] = item.read_bytes()
    return found


async def body(request: web.Request) -> dict[str, object]:
    try:
        data = await request.json()
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text="not a JSON object")
    return data


def make_app(bridge: Bridge) -> web.Application:
    app = web.Application(middlewares=[guard], client_max_size=16 * 1024)
    app.on_response_prepare.append(add_headers)
    static = static_files(files("zwoosht") / "static")
    static[""] = static["index.html"]

    async def get_static(request: web.Request) -> web.Response:
        name = request.match_info["name"]
        if name not in static:
            raise web.HTTPNotFound
        kind = mimetypes.guess_type(name or "index.html")[0] or "application/octet-stream"
        text = kind.startswith("text/") or kind.endswith(("javascript", "json", "+xml"))
        return web.Response(body=static[name], content_type=kind, charset="utf-8" if text else None)

    async def get_options(_request: web.Request) -> web.Response:
        return web.json_response(
            {
                "actions": {
                    "mywhoosh": sorted(MYWHOOSH),
                    "media": [f"media {name}" for name in MEDIA],
                    "key": [f"key {name}" for name in KEYS],
                },
                "built_in": {name: full(actions) for name, actions in PROFILES.items()},
            }
        )

    async def get_events(request: web.Request) -> web.StreamResponse:
        response = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
        await response.prepare(request)
        watcher = asyncio.Event()
        bridge.watchers.add(watcher)
        try:
            while True:
                watcher.clear()
                await response.write(f"data: {json.dumps(bridge.state())}\n\n".encode())
                while not watcher.is_set():
                    try:
                        await asyncio.wait_for(watcher.wait(), 20)
                    except TimeoutError:
                        await response.write(b": still here\n\n")
        except ConnectionError:
            return response
        finally:
            bridge.watchers.discard(watcher)

    async def change(request: web.Request) -> web.Response:
        data = await body(request)
        what = request.match_info["what"]
        try:
            if what == "buttons":
                bridge.settings.map(data.get("profile"), data.get("buttons"))
            elif what == "profile":
                bridge.settings.choose(data.get("choice"))
            elif what == "link":
                bridge.settings.allow_link(data.get("on"))
                await bridge.set_link(bridge.settings.link)
            elif not bridge.keyboard.ready:
                raise web.HTTPConflict(text="the keyboard is not available")
            else:
                await bridge.keyboard.pair()
        except ValueError as problem:
            raise web.HTTPBadRequest(text=str(problem)) from problem
        bridge.changed()
        return web.json_response(bridge.state())

    app.router.add_get("/api/options", get_options)
    app.router.add_get("/api/events", get_events)
    app.router.add_post("/api/{what:buttons|profile|link|pair}", change)
    app.router.add_get("/{name:.*}", get_static)
    return app


async def start(bridge: Bridge, port: int) -> web.AppRunner:
    runner = web.AppRunner(make_app(bridge), access_log=None, shutdown_timeout=1)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    log.info("page on port %d of this machine", port)
    return runner
