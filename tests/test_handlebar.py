"""Frames of the handlebar become presses and releases, each once."""

from zwoosht.handlebar import Handlebar


def varint(value: int) -> bytes:
    out = b""
    while value > 127:
        out += bytes([value & 127 | 128])
        value >>= 7
    return out + bytes([value])


def frame(mask: int = 0, paddle: tuple[int, int] | None = None) -> bytes:
    data = b"\x23\x08" + varint(0xFFFFFFFF & ~mask)
    if paddle:
        place, force = paddle
        body = b"\x08" + varint(place) + b"\x10" + varint((force << 1) ^ (force >> 31))
        data += b"\x1a" + bytes([len(body)]) + body
    return data


def presses(*frames: bytes) -> list[tuple[str, bool]]:
    got: list[tuple[str, bool]] = []
    bar = Handlebar(lambda name, down: got.append((name, down)))
    for data in frames:
        bar.frame(None, data)
    return got


def test_a_held_button_is_one_press() -> None:
    assert presses(frame(), frame(0x1000), frame(0x1000), frame()) == [
        ("shift_up_r", True),
        ("shift_up_r", False),
    ]


def test_a_light_touch_on_a_paddle_is_no_press() -> None:
    assert presses(frame(paddle=(0, 5))) == []
    assert presses(frame(paddle=(0, -80)), frame(paddle=(0, 5))) == [
        ("paddle_l", True),
        ("paddle_l", False),
    ]


def test_other_and_broken_frames_are_left_alone() -> None:
    assert presses(b"RideOn\x01\x03", b"\x15", b"", b"\x23\x1a\xff", b"\x23\x08\xff") == []
