import pytest

from evidencemaker.core.keyspec import KeyBinding, Registration
from evidencemaker.platform.base import RawInput

ESC, ENTER, CTRL, SHIFT, F8, F9 = 0x1B, 0x0D, 0xA2, 0xA0, 0x77, 0x78


def key(code, down=True, held=False, label="k"):
    return RawInput("key", code, down, held, label)


def mouse(code, down=True, held=False):
    return RawInput("mouse", code, down, held, f"mouse{code}")


def registration(previous=None, other=None, os="win"):
    return Registration(os, "capture", previous, other)


def feed(reg, *events):
    return [outcome for outcome in map(reg.feed, events) if outcome]


def test_plain_key_is_accepted_on_key_down():
    reg = registration()
    assert reg.feed(key(F8, label="F8")) == "accepted"
    assert reg.binding == KeyBinding("win", "key", F8) and reg.binding.label == "F8"
    assert reg.feed(key(F9)) is None


def test_escape_cancels_and_keeps_previous():
    previous = KeyBinding("win", "key", F8)
    reg = registration(previous)
    assert reg.feed(key(ESC)) == "canceled"
    assert reg.state == "canceled" and reg.binding == previous


@pytest.mark.parametrize("code", [1, 2])
def test_left_and_right_click_are_rejected_and_waiting_continues(code):
    reg = registration()
    assert reg.feed(mouse(code)) == "rejected"
    assert reg.reason == "left_right_click"
    assert reg.feed(mouse(4)) == "accepted"


def test_enter_alone_is_rejected():
    reg = registration()
    assert feed(reg, key(ENTER)) == ["rejected"]
    assert reg.reason == "enter_alone"


@pytest.mark.parametrize("event", [key(F9, held=True), mouse(4, held=True), key(ENTER, held=True)])
def test_input_with_a_modifier_held_is_a_combination(event):
    reg = registration()
    assert reg.feed(event) == "rejected" and reg.reason == "combination"


def test_ctrl_then_f9_is_reported_as_combination_only():
    reg = registration()
    assert reg.feed(key(CTRL)) is None
    assert reg.feed(key(F9, held=True)) == "rejected" and reg.reason == "combination"
    assert feed(reg, key(F9, down=False, held=True), key(CTRL, down=False)) == []


@pytest.mark.parametrize("code", [0x10, 0x11, 0x12, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0x5B, 0x5C])
def test_modifier_pressed_and_released_alone(code):
    reg = registration()
    assert reg.feed(key(code)) is None
    assert reg.feed(key(code)) is None  # autorepeat
    assert reg.feed(key(code, down=False)) == "rejected" and reg.reason == "modifier_alone"


def test_two_modifiers_are_a_combination():
    reg = registration()
    assert reg.feed(key(CTRL)) is None
    assert reg.feed(key(SHIFT, held=True)) == "rejected" and reg.reason == "combination"
    assert feed(reg, key(SHIFT, down=False, held=True), key(CTRL, down=False)) == []


@pytest.mark.parametrize("code", [3, 4, 5])
def test_middle_and_side_buttons_are_accepted(code):
    assert registration().feed(mouse(code)) == "accepted"


def test_same_key_as_the_other_slot_is_rejected():
    reg = registration(other=KeyBinding("win", "mouse", 4))
    assert reg.feed(mouse(4)) == "rejected" and reg.reason == "same_as_other_key"
    assert reg.feed(key(4)) == "accepted"  # a key and a mouse button with the same code differ


def test_releases_of_other_inputs_are_ignored():
    assert feed(registration(), key(F8, down=False), mouse(1, down=False)) == []


@pytest.mark.parametrize("event, outcome, reason", [
    (key(53), "canceled", None), (key(36), "rejected", "enter_alone"), (key(76), "rejected", "enter_alone"),
    (mouse(0), "rejected", "left_right_click"), (mouse(1), "rejected", "left_right_click"),
    (mouse(2), "accepted", None), (key(100), "accepted", None),
])
def test_mac_codes(event, outcome, reason):
    reg = registration(os="mac")
    assert reg.feed(event) == outcome and reg.reason == reason


@pytest.mark.parametrize("code", [54, 55, 56, 58, 59, 60, 61, 62, 63])
def test_mac_modifiers(code):
    reg = registration(os="mac")
    assert feed(reg, key(code), key(code, down=False)) == ["rejected"] and reg.reason == "modifier_alone"


def test_binding_json_round_trip_and_validation():
    binding = KeyBinding("win", "mouse", 4, "Mouse side button 1")
    assert KeyBinding.from_json(binding.to_json()).label == "Mouse side button 1"
    for bad in [None, {}, {**binding.to_json(), "code": -1}, {**binding.to_json(), "code": True},
                {**binding.to_json(), "os": "linux"}]:
        with pytest.raises(ValueError):
            KeyBinding.from_json(bad)
