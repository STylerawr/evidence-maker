"""Rules shared by both input hooks (contracts/platform-layer.md "InputHook")."""

import pytest

from evidencemaker.core.keyspec import KeyBinding, Registration
from evidencemaker.platform.hooklogic import HookLogic

F8, F9 = KeyBinding("win", "key", 0x77), KeyBinding("win", "key", 0x78)
SIDE = KeyBinding("win", "mouse", 4)


def make(mode="capture", capture=F8, red=None, own=(), front=100):
    logic = HookLogic("win")
    logic.set_own_pids(frozenset(own))
    logic.set_mode(mode, capture, red)
    foreground = {"pid": front}

    def event(kind, code, down, repeat=False):
        return logic.handle(kind, code, down, lambda: foreground["pid"], lambda: False, lambda: "label",
                            repeat=repeat)

    return logic, event, foreground


def test_off_passes_everything():
    _, event, _ = make(mode="off")
    for down in (True, False):
        assert event("key", 0x77, down) == (False, None, None)


def test_capture_suppresses_down_and_up_with_one_press():
    _, event, _ = make()
    assert event("key", 0x77, True) == (True, "capture", None)
    assert event("key", 0x77, True) == (True, None, None)  # repeat
    assert event("key", 0x77, False) == (True, None, None)
    assert event("key", 0x77, True)[1] == "capture"


def test_other_keys_pass():
    _, event, _ = make()
    assert event("key", 0x41, True) == (False, None, None)
    assert event("mouse", 0x77, True) == (False, None, None)


def test_red_key():
    _, event, _ = make(capture=SIDE, red=F9)
    assert event("key", 0x78, True)[1] == "red"
    assert event("mouse", 4, True)[1] == "capture"


def test_own_window_passes_down_repeat_and_up():
    _, event, foreground = make(own={100})
    assert event("key", 0x77, True) == (False, None, None)
    foreground["pid"] = 200
    assert event("key", 0x77, True) == (False, None, None)  # still the same physical press
    assert event("key", 0x77, False) == (False, None, None)
    assert event("key", 0x77, True)[1] == "capture"


@pytest.mark.parametrize("new_mode", ["off", "register"])
def test_mode_change_between_down_and_up_leaves_no_stray_up(new_mode):
    logic, event, _ = make()
    event("key", 0x77, True)
    logic.set_mode(new_mode, None, None)
    assert event("key", 0x77, True)[0] is True
    assert event("key", 0x77, False)[0] is True
    assert event("key", 0x41, False)[0] is False


def test_key_down_before_capture_keeps_its_up():
    logic, event, _ = make(mode="off")
    event("key", 0x77, True)
    logic.set_mode("capture", F8, None)
    assert event("key", 0x77, True, repeat=True) == (False, None, None)
    assert event("key", 0x77, False) == (False, None, None)


def test_every_mouse_down_is_a_new_press_even_if_an_up_was_lost():
    _, event, _ = make(capture=SIDE)
    assert event("mouse", 4, True)[1] == "capture"
    assert event("mouse", 4, True)[1] == "capture"


def test_register_reports_and_suppresses():
    _, event, _ = make(mode="register", capture=None)
    suppress, press, raw = event("key", 0x41, True)
    assert suppress and press is None and (raw.kind, raw.code, raw.is_down, raw.label) == ("key", 0x41, True, "label")
    assert event("key", 0x41, True) == (True, None, None)
    suppress, _, raw = event("key", 0x41, False)
    assert suppress and raw.is_down is False


@pytest.mark.parametrize("code", [1, 2])
def test_register_reports_left_right_but_passes_them(code):
    _, event, _ = make(mode="register", capture=None)
    for down in (True, False):
        suppress, _, raw = event("mouse", code, down)
        assert not suppress and raw.code == code


def test_register_release_of_a_key_pressed_before_is_not_suppressed():
    _, event, _ = make(mode="register", capture=None)
    suppress, _, raw = event("key", 0xA2, False)
    assert not suppress and raw is not None


@pytest.mark.parametrize("events, reason", [
    ([(0xA2, True), (0x78, True)], "combination"),  # Ctrl+F9
    ([(0x5B, True), (0x45, True)], "combination"),  # Win+E
    ([(0xA2, True), (0xA0, True)], "combination"),  # Ctrl+Shift
    ([(0xA2, True), (0xA2, False)], "modifier_alone"),
])
def test_suppressed_modifiers_count_as_held(events, reason):
    """Windows does not update its async key state for a suppressed key, so the hook has to remember it."""
    _, event, _ = make(mode="register", capture=None)
    registration = Registration("win", "capture", None, None)
    outcomes = [registration.feed(event("key", code, down)[2]) for code, down in events]
    assert [o for o in outcomes if o] == ["rejected"] and registration.reason == reason


def test_a_released_modifier_is_no_longer_held():
    _, event, _ = make(mode="register", capture=None)
    event("key", 0xA2, True)
    event("key", 0xA2, False)
    assert event("key", 0x78, True)[2].modifiers_held is False
