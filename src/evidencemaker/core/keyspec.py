"""Capture key bindings and their registration rules (data-model.md "KeyBinding", "Registration")."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class KeyBinding:
    os: str  # "win" | "mac"
    kind: str  # "key" | "mouse"
    code: int
    label: str = field(compare=False, default="")  # display only, never logged

    def to_json(self) -> dict:
        return {"os": self.os, "kind": self.kind, "code": self.code, "label": self.label}

    @classmethod
    def from_json(cls, data) -> "KeyBinding":
        if not (isinstance(data, dict)
                and data.get("os") in ("win", "mac")
                and data.get("kind") in ("key", "mouse")
                and type(data.get("code")) is int and data["code"] >= 0
                and isinstance(data.get("label"), str)):
            raise ValueError("invalid key binding")
        return cls(data["os"], data["kind"], data["code"], data["label"])


@dataclass(frozen=True)
class _Codes:
    escape: int
    enter: frozenset
    modifiers: frozenset
    left_right: frozenset  # mouse codes


_CODES = {
    # Windows virtual-key codes: Shift, Ctrl, Alt (generic, left, right) and the Windows keys. Fn is not reported.
    "win": _Codes(0x1B, frozenset({0x0D}), frozenset({0x10, 0x11, 0x12, 0x5B, 0x5C, *range(0xA0, 0xA6)}),
                  frozenset({1, 2})),
    # Mac CGKeyCode: Command, Shift, Option, Control (left, right) and Fn; Return and keypad Enter.
    "mac": _Codes(53, frozenset({36, 76}), frozenset({54, 55, 56, 58, 59, 60, 61, 62, 63}), frozenset({0, 1})),
}


def is_modifier(os_name: str, code: int) -> bool:
    return code in _CODES[os_name].modifiers


def is_left_or_right_button(os_name: str, code: int) -> bool:
    return code in _CODES[os_name].left_right


class Registration:
    """Waiting for one key or button of one slot (data-model.md "Registration", research R3).

    ``feed`` takes raw hook events and returns "accepted", "rejected" (keeps waiting), "canceled" or None.
    """

    def __init__(self, os_name: str, slot: str, previous: KeyBinding | None, other: KeyBinding | None):
        self.os_name, self.slot, self.previous, self.other = os_name, slot, previous, other
        self.state = "waiting"
        self.reason: str | None = None
        self.binding = previous
        self._modifier: int | None = None  # a modifier pressed with nothing else so far

    def feed(self, raw) -> str | None:
        if self.state in ("accepted", "canceled"):
            return None
        codes = _CODES[self.os_name]
        is_key = raw.kind == "key"
        if not raw.is_down:
            if is_key and raw.code == self._modifier:
                self._modifier = None
                return self._reject("modifier_alone")
            return None
        if not is_key and raw.code in codes.left_right:
            self._modifier = None
            return self._reject("left_right_click")
        if is_key and raw.code == codes.escape:
            self.state, self.reason, self.binding = "canceled", None, self.previous
            return "canceled"
        if is_key and raw.code in codes.modifiers:
            if raw.modifiers_held:
                self._modifier = None
                return self._reject("combination")
            self._modifier = raw.code
            return None
        self._modifier = None
        if raw.modifiers_held:
            return self._reject("combination")
        if is_key and raw.code in codes.enter:
            return self._reject("enter_alone")
        binding = KeyBinding(self.os_name, raw.kind, raw.code, raw.label)
        if binding == self.other:
            return self._reject("same_as_other_key")
        self.state, self.reason, self.binding = "accepted", None, binding
        return "accepted"

    def _reject(self, reason: str) -> str:
        self.state, self.reason = "rejected", reason
        return "rejected"
