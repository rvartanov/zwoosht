"""The Zwift Ride handlebar over Bluetooth LE."""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Iterator
from typing import Any

from bleak import BleakClient, BleakScanner
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
from bleak.exc import BleakError
from dbus_fast import BusType, DBusError
from dbus_fast.aio import MessageBus

log = logging.getLogger(__name__)

SERVICES = (
    "0000fc82-0000-1000-8000-00805f9b34fb",
    "00000001-19ca-4651-86e5-fa29dcdd09d1",
)
BUTTONS_CHAR = "00000002-19ca-4651-86e5-fa29dcdd09d1"
WRITE_CHAR = "00000003-19ca-4651-86e5-fa29dcdd09d1"
REPLY_CHAR = "00000004-19ca-4651-86e5-fa29dcdd09d1"
FIRMWARE_CHAR = "00002a26-0000-1000-8000-00805f9b34fb"
NAME = "Zwift Ride"
ZWIFT = 0x094A
LEFT = 0x08  # the left half passes on the buttons of the right half as well
RIDE_ON = b"RideOn"
OP_BUTTONS = 0x23

MASKS = {
    "left": 0x1, "up": 0x2, "right": 0x4, "down": 0x8,
    "a": 0x10, "b": 0x20, "y": 0x40, "z": 0x80,
    "shift_up_l": 0x100, "shift_dn_l": 0x200, "powerup_l": 0x400, "onoff_l": 0x800,
    "shift_up_r": 0x1000, "shift_dn_r": 0x2000, "powerup_r": 0x4000, "onoff_r": 0x8000,
}  # fmt: skip
PADDLES = {0: "paddle_l", 1: "paddle_r"}
PADDLE_MIN = 25


def varint(data: bytes, i: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = data[i]
        value |= (byte & 0x7F) << shift
        i, shift = i + 1, shift + 7
        if not byte & 0x80:
            return value, i
        if shift > 63:
            raise ValueError("varint")


def fields(data: bytes) -> Iterator[tuple[int, int | bytes]]:
    i = 0
    while i < len(data):
        key, i = varint(data, i)
        value: int | bytes
        if key & 7 == 0:
            value, i = varint(data, i)
        elif key & 7 == 2:
            size, i = varint(data, i)
            if i + size > len(data):
                raise ValueError("length")
            value, i = data[i : i + size], i + size
        else:
            raise ValueError("wire type")
        yield key >> 3, value


def held_buttons(body: bytes) -> set[str]:
    """The buttons that are down in one frame. A bit that is clear is a button held."""
    held: set[str] = set()
    for number, value in fields(body):
        if number == 1 and isinstance(value, int):
            held |= {name for name, mask in MASKS.items() if not value & mask}
        elif number == 3 and isinstance(value, bytes):
            place = {n: v for n, v in fields(value) if isinstance(v, int)}
            raw = place.get(2, 0)
            force = (raw >> 1) ^ -(raw & 1)
            if abs(force) >= PADDLE_MIN and place.get(1, 0) in PADDLES:
                held.add(PADDLES[place.get(1, 0)])
    return held


async def drop_leftovers() -> None:
    """End a connection that an earlier run left behind: the handlebar is silent until then."""
    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    try:
        root = bus.get_proxy_object("org.bluez", "/", await bus.introspect("org.bluez", "/"))
        manager: Any = root.get_interface("org.freedesktop.DBus.ObjectManager")
        for path, interfaces in (await manager.call_get_managed_objects()).items():
            device = interfaces.get("org.bluez.Device1", {})
            if "Name" not in device or not device["Connected"].value:
                continue
            if device["Name"].value == NAME:
                log.info("old connection to the handlebar ended")
                found = bus.get_proxy_object(
                    "org.bluez", path, await bus.introspect("org.bluez", path)
                )
                interface: Any = found.get_interface("org.bluez.Device1")
                await interface.call_disconnect()
    finally:
        bus.disconnect()


class Handlebar:
    def __init__(
        self,
        on_button: Callable[[str, bool], None],
        on_state: Callable[[bool], Awaitable[None]] | None = None,
    ) -> None:
        self.on_button = on_button
        self.on_state = on_state
        self.held: set[str] = set()

    def frame(self, _char: object, raw: bytes | bytearray) -> None:
        data = bytes(raw)
        if not data or data.startswith(RIDE_ON) or data[0] != OP_BUTTONS:
            return
        try:
            self.update(held_buttons(data[1:]))
        except (ValueError, IndexError):
            log.warning("unreadable frame of %d bytes", len(data))

    def update(self, now: set[str]) -> None:
        before, self.held = self.held, now
        for name in sorted(before - now):
            self.on_button(name, False)
        for name in sorted(now - before):
            self.on_button(name, True)

    async def run(self) -> None:
        """Find the handlebar, hold it, and look again when it goes away."""

        def is_left(_device: BLEDevice, seen: AdvertisementData) -> bool:
            return seen.manufacturer_data.get(ZWIFT, b"\0")[:1] == bytes([LEFT])

        leftovers = True
        while True:
            try:
                if leftovers:
                    await drop_leftovers()
                leftovers = False
                device = await BleakScanner.find_device_by_filter(is_left, timeout=30)
                if device is None:
                    await asyncio.sleep(1)
                    continue
                gone = asyncio.Event()

                def ended(_: BleakClient, gone: asyncio.Event = gone) -> None:
                    gone.set()

                async with BleakClient(device, timeout=20, disconnected_callback=ended) as client:
                    if not any(client.services.get_service(s) for s in SERVICES):
                        log.error("the handlebar hides its buttons: open the Zwift app once")
                    if client.services.get_characteristic(FIRMWARE_CHAR):
                        raw = await client.read_gatt_char(FIRMWARE_CHAR)
                        log.info("firmware %s", bytes(raw).decode("ascii", "replace").strip("\0"))
                    await client.start_notify(BUTTONS_CHAR, self.frame)
                    await client.start_notify(REPLY_CHAR, self.frame)
                    await client.write_gatt_char(WRITE_CHAR, RIDE_ON, response=False)
                    log.info("handlebar connected")
                    if self.on_state:
                        await self.on_state(True)
                    await gone.wait()
                log.info("handlebar gone")
            except (BleakError, DBusError, TimeoutError, OSError, EOFError) as problem:
                log.warning("handlebar: %s %s", type(problem).__name__, problem)
                leftovers = True
                await asyncio.sleep(3)
            finally:
                self.update(set())
                if self.on_state:
                    await self.on_state(False)
