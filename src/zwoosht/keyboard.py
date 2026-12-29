# mypy: ignore-errors
# The D-Bus library reads the types of a method from its annotations.
# ruff: noqa: F722, F821, UP037
"""A Bluetooth LE keyboard with media keys (HID over GATT) on BlueZ."""

import asyncio
import logging

from zwoosht.profiles import KEYS, MEDIA

log = logging.getLogger(__name__)

PAIR_S = 900  # how long a new tablet may pair
REPORT_MAP = bytes.fromhex(
    "05010906a1018501"  # keyboard, report 1
    "050719e029e71500250175019508" "8102"  # eight modifiers
    "95017508" "8101"  # reserved
    "95067508150025650507190029658100c0"  # six keys
    "050c0901a1018502"  # media, report 2
    "150026ff0319002aff03751095018100c0"  # one key
)  # fmt: skip
ROOT = "/zwoosht"


class Keyboard:
    """A Bluetooth LE keyboard (HID over GATT) on BlueZ."""

    def __init__(self) -> None:
        self.bus = self.adapter = None
        self.keys, self.media = [], []
        self.reports = {}
        self.guests = set()  # device paths that read the keyboard
        self.on = False
        self.ready = False
        self.pair_until = 0.0
        self.on_change = lambda: None

    async def start(self) -> None:
        from dbus_fast import BusType, DBusError, PropertyAccess, Variant
        from dbus_fast.aio import MessageBus
        from dbus_fast.service import ServiceInterface, dbus_property, method

        keyboard = self
        self.variant = Variant

        class Service(ServiceInterface):
            def __init__(self, uuid):
                super().__init__("org.bluez.GattService1")
                self.uuid = uuid

            @dbus_property(PropertyAccess.READ)
            def UUID(self) -> "s":
                return self.uuid

            @dbus_property(PropertyAccess.READ)
            def Primary(self) -> "b":
                return True

        class Value(ServiceInterface):
            """A characteristic or descriptor with a fixed or notified value."""

            def __init__(self, interface, uuid, parent, value, flags):
                super().__init__(interface)
                self.uuid, self.parent, self.value, self.flags = uuid, parent, value, flags

            @dbus_property(PropertyAccess.READ)
            def UUID(self) -> "s":
                return self.uuid

            @dbus_property(PropertyAccess.READ)
            def Flags(self) -> "as":
                return self.flags

            @method()
            def ReadValue(self, options: "a{sv}") -> "ay":
                if "device" in options:
                    keyboard.guests.add(options["device"].value)
                offset = options["offset"].value if "offset" in options else 0
                return self.value[offset:]

        class Characteristic(Value):
            def __init__(self, uuid, parent, value, flags):
                super().__init__("org.bluez.GattCharacteristic1", uuid, parent, value, flags)
                self.notifying = False

            @dbus_property(PropertyAccess.READ)
            def Service(self) -> "o":
                return self.parent

            @method()
            def WriteValue(self, value: "ay", options: "a{sv}"):
                pass  # protocol mode and suspend: nothing to do

            @method()
            def StartNotify(self):
                self.notifying = True
                keyboard.on_change()
                log.info("keyboard in use")

            @method()
            def StopNotify(self):
                self.notifying = False
                keyboard.on_change()

            @dbus_property(PropertyAccess.READ)
            def Value(self) -> "ay":
                return self.value

            def send(self, value):
                self.value = value
                if self.notifying:
                    self.emit_properties_changed({"Value": value})

        class Descriptor(Value):
            def __init__(self, uuid, parent, value, flags):
                super().__init__("org.bluez.GattDescriptor1", uuid, parent, value, flags)

            @dbus_property(PropertyAccess.READ)
            def Characteristic(self) -> "o":
                return self.parent

        class Advert(ServiceInterface):
            def __init__(self) -> None:
                super().__init__("org.bluez.LEAdvertisement1")

            @dbus_property(PropertyAccess.READ)
            def Type(self) -> "s":
                return "peripheral"

            @dbus_property(PropertyAccess.READ)
            def ServiceUUIDs(self) -> "as":
                return ["1812"]

            @dbus_property(PropertyAccess.READ)
            def Appearance(self) -> "q":
                return 0x03C1

            @dbus_property(PropertyAccess.READ)
            def LocalName(self) -> "s":
                return "Zwoosht"

            @dbus_property(PropertyAccess.READ)
            def Discoverable(self) -> "b":
                return True

            @method()
            def Release(self):
                pass

        class Agent(ServiceInterface):
            """Says yes to a new tablet while pairing is open, and no at any other time."""

            def __init__(self) -> None:
                super().__init__("org.bluez.Agent1")

            def check(self):
                if asyncio.get_running_loop().time() > keyboard.pair_until:
                    raise DBusError("org.bluez.Error.Rejected", "pairing is closed")

            @method()
            def RequestAuthorization(self, device: "o"):
                self.check()

            @method()
            def RequestConfirmation(self, device: "o", passkey: "u"):
                self.check()

            @method()
            def AuthorizeService(self, device: "o", uuid: "s"):
                self.check()

            @method()
            def Cancel(self):
                pass

            @method()
            def Release(self):
                pass

        self.bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        hid, battery = ROOT + "/hid", ROOT + "/battery"
        self.bus.export(hid, Service("1812"))
        self.bus.export(battery, Service("180f"))
        read, write = ["encrypt-read"], ["read", "write-without-response"]
        for name, uuid, value, flags in (
            ("mode", "2a4e", b"\1", write),
            ("info", "2a4a", b"\x11\1\0\2", read),
            ("map", "2a4b", REPORT_MAP, read),
            ("control", "2a4c", b"\0", ["write-without-response"]),
            ("keys", "2a4d", bytes(8), [*read, "notify"]),
            ("media", "2a4d", bytes(2), [*read, "notify"]),
        ):
            item = Characteristic(uuid, hid, value, flags)
            self.bus.export(f"{hid}/{name}", item)
            if uuid == "2a4d":
                self.reports[name] = item
                number = 1 if name == "keys" else 2
                self.bus.export(
                    f"{hid}/{name}/reference",
                    Descriptor("2908", f"{hid}/{name}", bytes([number, 1]), read),
                )
        self.bus.export(
            battery + "/level", Characteristic("2a19", battery, b"\x64", ["read", "notify"])
        )
        self.bus.export(ROOT + "/advert", Advert())
        self.bus.export(ROOT + "/agent", Agent())
        self.adapter = await self.proxy("/org/bluez/hci0")
        properties = self.adapter.get_interface("org.freedesktop.DBus.Properties")
        await properties.call_set("org.bluez.Adapter1", "Alias", Variant("s", "Zwoosht"))
        await properties.call_set("org.bluez.Adapter1", "Pairable", Variant("b", False))
        agents = (await self.proxy("/org/bluez")).get_interface("org.bluez.AgentManager1")
        await agents.call_register_agent(ROOT + "/agent", "NoInputNoOutput")
        await agents.call_request_default_agent(ROOT + "/agent")
        await self.adapter.get_interface("org.bluez.GattManager1").call_register_application(
            ROOT, {}
        )
        self.ready = True
        log.info("keyboard ready")

    async def proxy(self, path):
        return self.bus.get_proxy_object(
            "org.bluez", path, await self.bus.introspect("org.bluez", path)
        )

    def state(self) -> dict[str, object]:
        left = 0.0
        if self.ready:
            left = max(0.0, self.pair_until - asyncio.get_running_loop().time())
        return {
            "ready": self.ready,
            "in_use": any(report.notifying for report in self.reports.values()),
            "pairing": round(left),
        }

    async def pair(self) -> None:
        """Let a new tablet pair for a few minutes."""
        properties = self.adapter.get_interface("org.freedesktop.DBus.Properties")
        await properties.call_set(
            "org.bluez.Adapter1", "PairableTimeout", self.variant("u", PAIR_S)
        )
        await properties.call_set("org.bluez.Adapter1", "Pairable", self.variant("b", True))
        self.pair_until = asyncio.get_running_loop().time() + PAIR_S
        log.info("pairing open for %d s", PAIR_S)
        self.on_change()

    async def show(self, on: bool) -> None:
        """Be there while the handlebar is on, so the tablet keeps its own keyboard otherwise."""
        if on == self.on or not self.bus:
            return
        self.on = on
        manager = self.adapter.get_interface("org.bluez.LEAdvertisingManager1")
        try:
            if on:
                await manager.call_register_advertisement(ROOT + "/advert", {})
                return
            await manager.call_unregister_advertisement(ROOT + "/advert")
        except Exception as problem:  # noqa: BLE001 - the buttons for MyWhoosh go on without it
            log.warning("keyboard: %s", problem)
        guests, self.guests = self.guests, set()
        for path in guests:
            try:
                await (await self.proxy(path)).get_interface("org.bluez.Device1").call_disconnect()
            except Exception as problem:  # noqa: BLE001 - it may be gone already
                log.info("keyboard: %s", problem)

    def press(self, action: str, down: bool) -> bool:
        """False when nothing is listening or the action is no key."""
        kind, _, name = action.partition(" ")
        held, codes = (self.keys, KEYS) if kind == "key" else (self.media, MEDIA)
        code = codes.get(name)
        if code is None or not self.reports:
            return False
        if down and code not in held:
            held.append(code)
        elif not down and code in held:
            held.remove(code)
        if kind == "key":
            self.reports["keys"].send(bytes([0, 0, *held[:6]]).ljust(8, b"\0"))
        else:
            self.reports["media"].send((held[-1] if held else 0).to_bytes(2, "little"))
        return self.reports["keys" if kind == "key" else "media"].notifying
