"""The reports a tablet gets, and their description."""

from zwoosht.keyboard import REPORT_MAP, Keyboard


class Report:
    def __init__(self) -> None:
        self.notifying = True
        self.sent: list[str] = []

    def send(self, value: bytes) -> None:
        self.sent.append(value.hex())


def keyboard() -> tuple[Keyboard, Report, Report]:
    board, keys, media = Keyboard(), Report(), Report()
    board.reports = {"keys": keys, "media": media}
    return board, keys, media


def test_two_keys_at_once() -> None:
    board, keys, _ = keyboard()
    for name, down in (("up", True), ("a", True), ("up", False), ("a", False)):
        assert board.press("key " + name, down)
    assert keys.sent == [
        "0000520000000000",
        "0000520400000000",
        "0000040000000000",
        "0000000000000000",
    ]


def test_a_media_key() -> None:
    board, _, media = keyboard()
    assert board.press("media louder", True) and board.press("media louder", False)
    assert media.sent == ["e900", "0000"]


def test_nothing_is_claimed_without_a_listener() -> None:
    board, keys, _ = keyboard()
    keys.notifying = False
    assert not board.press("key up", True)
    assert not Keyboard().press("key up", True)


def test_the_report_map_is_whole() -> None:
    i = depth = 0
    while i < len(REPORT_MAP):
        depth += (REPORT_MAP[i] & 0xFC == 0xA0) - (REPORT_MAP[i] & 0xFC == 0xC0)
        i += 1 + (0, 1, 2, 4)[REPORT_MAP[i] & 3]
    assert (i, depth) == (len(REPORT_MAP), 0)
