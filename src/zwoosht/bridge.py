"""Buttons in, MyWhoosh and the keyboard out."""

import asyncio
import json
import logging
import signal
from functools import partial

from zwoosht.handlebar import Handlebar
from zwoosht.keyboard import Keyboard
from zwoosht.profiles import SWITCH
from zwoosht.settings import Settings

log = logging.getLogger(__name__)

OBC_PORT, LINK_PORT = 36867, 21587
OBC = {
    "harder": 0x01, "easier": 0x02, "up": 0x10, "down": 0x11, "select": 0x14, "back": 0x15,
    "steer_left": 0x18, "steer_right": 0x19, "emote": 0x20, "uturn": 0x37, "camera": 0x40,
}  # fmt: skip
CAMERAS, EMOTES = 5, 7  # what MyWhoosh Link counts through


def app_info(data: bytes) -> tuple[str, str, list[int]] | None:
    """(name, version, button ids) of an App Info message, or None while it is incomplete."""
    try:
        i = 2
        texts = []
        for _ in range(2):
            size = data[i]
            texts.append(data[i + 1 : i + 1 + size].decode("utf-8", "replace"))
            i += 1 + size
        count = data[i]
        ids = data[i + 1 : i + 1 + count]
    except IndexError:
        return None
    return (texts[0], texts[1], list(ids)) if len(ids) == count else None


class Bridge:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()
        self.watchers: set[asyncio.Event] = set()
        self.handlebar = False
        self.pressed: set[str] = set()
        self.link_server: asyncio.Server | None = None
        self.obc: set[asyncio.StreamWriter] = set()
        self.link: set[asyncio.StreamWriter] = set()
        self.ids: list[int] | None = None
        self.turn = {"camera": 0, "emote": 0}
        self.keyboard = Keyboard()
        self.keyboard.on_change = self.changed
        # button -> the action it started, so its release fits a changed profile
        self.down: dict[str, str] = {}

    def changed(self) -> None:
        """Tell every open page."""
        for watcher in self.watchers:
            watcher.set()

    def profile(self) -> str:
        if self.settings.choice != "auto":
            return self.settings.choice
        return self.automatic()

    def automatic(self) -> str:
        return "mywhoosh" if self.obc or self.link else "media"

    def switch(self) -> None:
        """The other profile; back to automatic when that gives the same one."""
        other = "media" if self.profile() == "mywhoosh" else "mywhoosh"
        self.settings.choose("auto" if other == self.automatic() else other)
        log.info("profile: %s", other)
        self.changed()

    def state(self) -> dict[str, object]:
        return {
            "handlebar": self.handlebar,
            "mywhoosh": bool(self.obc or self.link),
            "link_connected": bool(self.link),
            "keyboard": self.keyboard.state(),
            "profile": self.profile(),
            "pressed": sorted(self.pressed),
            **self.settings.shown(),
        }

    async def show(self, on: bool) -> None:
        self.handlebar = on
        if not on:
            self.pressed.clear()
        self.changed()
        await self.keyboard.show(on)

    @staticmethod
    def write(clients: set[asyncio.StreamWriter], data: bytes) -> None:
        for writer in clients:
            if not writer.is_closing():
                writer.write(data)

    def button(self, name: str, down: bool) -> None:
        (self.pressed.add if down else self.pressed.discard)(name)
        self.changed()
        if down:
            action = self.settings.profiles[self.profile()].get(name)
        else:
            action = self.down.pop(name, None)
        if action is None:
            return
        if action == SWITCH:
            if down:
                self.switch()
            return
        if down:
            self.down[name] = action
        if action.startswith(("key ", "media ")):
            listening = self.keyboard.press(action, down)
            if down:
                log.info("%s: %s -> %s", name, action, "keyboard" if listening else "nowhere")
            return
        # Once only: shifting and steering over the main connection, the rest over Link.
        main = action in ("harder", "easier", "steer_left", "steer_right")
        if self.link and not (self.obc and main):
            self.write(self.link, self.link_message(action, down))
            way = "link"
        elif self.obc and action in OBC:
            self.write(self.obc, bytes([0x01, OBC[action], int(down)]))
            way = "obc" if self.ids is None or OBC[action] in self.ids else "obc, not in its list"
        else:
            way = "nowhere"
        if down:
            log.info("%s: %s -> %s", name, action, way)

    def link_message(self, action: str, down: bool) -> bytes:
        what: dict[str, str]
        if action in ("steer_left", "steer_right"):
            what = {"Steering": ("-1" if action == "steer_left" else "1") if down else "0"}
        elif not down:
            return b""
        elif action in self.turn:
            key, count = ("CameraAngle", CAMERAS) if action == "camera" else ("Emote", EMOTES)
            self.turn[action] = self.turn[action] % count + 1
            what = {key: str(self.turn[action])}
        else:
            what = {
                "harder": {"GearShifting": "1"},
                "easier": {"GearShifting": "-1"},
                "uturn": {"UTurn": "true"},
                "tuck": {"Tuck": "true"},
            }.get(action, {})
        if not what:
            return b""
        return json.dumps({"MessageType": "Controls", "InGameControls": what}).encode() + b"\n"

    async def client(
        self,
        clients: set[asyncio.StreamWriter],
        name: str,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        clients.add(writer)
        self.changed()
        peer = (writer.get_extra_info("peername") or ("?",))[0]
        log.info("MyWhoosh connected (%s, %s)", name, "IPv4" if "." in peer else "IPv6")
        waiting = b""
        try:
            # Say nothing first: MyWhoosh expects a silent controller, as BikeControl is.
            while data := await reader.read(1024):
                if name != "obc":
                    continue  # a stream about all riders nearby: never read, never logged
                waiting = (waiting + data)[-1024:]
                if waiting[0] != 0x04:
                    waiting = b""
                elif info := app_info(waiting):
                    waiting, self.ids = b"", info[2]
                    takes = [hex(i) for i in info[2]]
                    log.info("%s %s takes %s", info[0][:32], info[1][:32], takes)
        except OSError as problem:
            log.info("%s: %s", name, problem)
        finally:
            clients.discard(writer)
            self.changed()
            if not self.obc:
                self.ids = None
            writer.close()
            log.info("MyWhoosh gone (%s)", name)

    async def set_link(self, on: bool) -> None:
        """Listen for MyWhoosh Link, or leave it to the Link app on another device."""
        if on and self.link_server is None:
            self.link_server = await asyncio.start_server(
                partial(self.client, self.link, "link"), None, LINK_PORT
            )
        elif not on and self.link_server is not None:
            self.link_server.close()
            self.link_server = None
            for writer in list(self.link):
                writer.close()
        self.changed()

    async def run(self) -> None:
        await asyncio.start_server(partial(self.client, self.obc, "obc"), None, OBC_PORT)
        await self.set_link(self.settings.link)
        try:
            await self.keyboard.start()
        except Exception as problem:  # noqa: BLE001 - MyWhoosh works without the keyboard
            log.error("keyboard: %s %s", type(problem).__name__, problem)
        tasks: set[asyncio.Task[None]] = set()

        def pair() -> None:
            task = asyncio.create_task(self.keyboard.pair())
            tasks.add(task)
            task.add_done_callback(tasks.discard)

        asyncio.get_running_loop().add_signal_handler(signal.SIGUSR1, pair)
        await Handlebar(self.button, self.show).run()
