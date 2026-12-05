"""The decisions both input hooks share (contracts/platform-layer.md "InputHook"). No OS calls.

``handle`` runs inside the OS hook, so it is constant time and does no I/O and no locking: the settings
are one immutable snapshot that ``set_mode`` and ``set_own_pids`` replace.
"""

from ..core.keyspec import is_left_or_right_button, is_modifier
from .base import RawInput

_PASS = (False, None, None)
_SUPPRESS = (True, None, None)


class HookLogic:
    def __init__(self, os_name: str):
        self.os_name = os_name
        self._mode = ("off", None, None)  # mode, capture key, red key
        self._own_pids: frozenset = frozenset()
        self._down: set = set()  # inputs currently pressed, as far as the hook has seen
        self._suppressed: set = set()  # inputs whose down was suppressed

    def set_mode(self, mode, capture_key, red_key) -> None:
        self._mode = (mode, capture_key, red_key)

    def set_own_pids(self, pids) -> None:
        self._own_pids = frozenset(pids)

    @property
    def mode(self) -> str:
        return self._mode[0]

    def handle(self, kind, code, is_down, foreground_pid, modifiers_held, label, repeat=False):
        """Return ``(suppress, press kind or None, RawInput or None)``.

        ``foreground_pid``, ``modifiers_held`` and ``label`` are called only when needed.
        """
        mode, capture_key, red_key = self._mode
        key = (kind, code)
        passthrough_button = kind == "mouse" and is_left_or_right_button(self.os_name, code)

        def raw():
            # The OS key state does not reflect a suppressed key, so held suppressed modifiers count too.
            suppressed = any(k == "key" and (k, c) != key and is_modifier(self.os_name, c)
                             for k, c in self._suppressed)
            return RawInput(kind, code, is_down, suppressed or modifiers_held(), label())

        if not is_down:
            self._down.discard(key)
            suppress = key in self._suppressed  # an up is suppressed iff its down was
            self._suppressed.discard(key)
            return (suppress, None, raw() if mode == "register" else None)

        # A repeated down of a held key follows the decision made for its first down. Mouse buttons do not
        # repeat, so a second down means that an up was lost.
        if kind == "key" and (repeat or key in self._down):
            self._down.add(key)
            return _SUPPRESS if key in self._suppressed else _PASS
        self._down.add(key)
        self._suppressed.discard(key)

        if mode == "register":
            if passthrough_button:
                return (False, None, raw())
            self._suppressed.add(key)
            return (True, None, raw())
        if mode == "capture":
            for press, binding in (("capture", capture_key), ("red", red_key)):
                if binding is not None and (binding.kind, binding.code) == key:
                    if foreground_pid() in self._own_pids:
                        return _PASS
                    self._suppressed.add(key)
                    return (True, press, None)
        return _PASS
