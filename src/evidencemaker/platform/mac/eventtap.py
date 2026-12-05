"""Modifying CGEventTap on a thread with its own CFRunLoop (research R2, R3).

The callback only decides and enqueues. The frontmost PID is cached on the main thread so that the
callback reads an integer. ``Press.hwnd_or_none`` carries that PID on Mac.
"""

import threading
from datetime import datetime

import AppKit
import Foundation
import Quartz

from ..base import Press
from ..hooklogic import HookLogic
from . import keynames

# keycode -> device-dependent flag bit, which tells left and right apart
_MODIFIER_BITS = {59: 0x1, 56: 0x2, 60: 0x4, 55: 0x8, 54: 0x10, 58: 0x20, 61: 0x40, 62: 0x2000, 63: 0x800000}
_FN = 63
_HELD_MASK = 0x1 | 0x2 | 0x4 | 0x8 | 0x10 | 0x20 | 0x40 | 0x2000
_MOUSE_EVENTS = {}


class MacInputHook:
    def __init__(self):
        self._logic = HookLogic("mac")
        self._on_press = self._on_register = None
        self._front_pid = 0
        self._observer = None
        self._thread = None
        self._loop = None
        self._tap = None
        self._ready = threading.Event()

    def start(self, on_press, on_register_event) -> None:
        """Call on the main thread: the activation observer is registered here."""
        self._on_press, self._on_register = on_press, on_register_event
        _MOUSE_EVENTS.update({
            Quartz.kCGEventLeftMouseDown: True, Quartz.kCGEventLeftMouseUp: False,
            Quartz.kCGEventRightMouseDown: True, Quartz.kCGEventRightMouseUp: False,
            Quartz.kCGEventOtherMouseDown: True, Quartz.kCGEventOtherMouseUp: False,
        })
        workspace = AppKit.NSWorkspace.sharedWorkspace()
        front = workspace.frontmostApplication()
        self._front_pid = front.processIdentifier() if front is not None else 0
        self._observer = workspace.notificationCenter().addObserverForName_object_queue_usingBlock_(
            AppKit.NSWorkspaceDidActivateApplicationNotification, None, Foundation.NSOperationQueue.mainQueue(),
            self._activated)
        self._start_tap()

    def set_mode(self, mode, capture_key, red_key) -> None:
        self._logic.set_mode(mode, capture_key, red_key)
        if mode != "off" and (self._thread is None or not self._thread.is_alive()):
            self._start_tap()  # Accessibility may have been granted since the last attempt

    def set_own_pids(self, pids) -> None:
        self._logic.set_own_pids(pids)

    def stop(self) -> None:
        self._logic.set_mode("off", None, None)
        if self._loop is not None:
            Quartz.CFRunLoopStop(self._loop)
        if self._thread is not None:
            self._thread.join(2)

    def _activated(self, notification) -> None:
        application = notification.userInfo()[AppKit.NSWorkspaceApplicationKey]
        self._front_pid = application.processIdentifier()

    def _start_tap(self) -> None:
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, name="eventtap", daemon=True)
        self._thread.start()
        self._ready.wait(2)

    # ----- tap thread -----
    def _run(self) -> None:
        mask = 0
        for event in (Quartz.kCGEventKeyDown, Quartz.kCGEventKeyUp, Quartz.kCGEventFlagsChanged, *_MOUSE_EVENTS):
            mask |= Quartz.CGEventMaskBit(event)
        self._tap = Quartz.CGEventTapCreate(
            Quartz.kCGSessionEventTap, Quartz.kCGHeadInsertEventTap, Quartz.kCGEventTapOptionDefault, mask,
            self._callback, None)
        if self._tap is None:  # Accessibility is not permitted; Start Capture reports it (FR-077)
            self._ready.set()
            return
        source = Quartz.CFMachPortCreateRunLoopSource(None, self._tap, 0)
        self._loop = Quartz.CFRunLoopGetCurrent()
        Quartz.CFRunLoopAddSource(self._loop, source, Quartz.kCFRunLoopCommonModes)
        Quartz.CGEventTapEnable(self._tap, True)
        self._ready.set()
        Quartz.CFRunLoopRun()
        Quartz.CGEventTapEnable(self._tap, False)

    def _callback(self, proxy, event_type, event, refcon):
        try:
            if event_type in (Quartz.kCGEventTapDisabledByTimeout, Quartz.kCGEventTapDisabledByUserInput):
                Quartz.CGEventTapEnable(self._tap, True)
                return event
            if self._decide(event_type, event):
                return None
        except Exception:
            pass  # an error must never block input
        return event

    def _decide(self, event_type, event) -> bool:
        flags = Quartz.CGEventGetFlags(event)
        repeat = False
        if event_type in _MOUSE_EVENTS:
            kind, is_down = "mouse", _MOUSE_EVENTS[event_type]
            code = Quartz.CGEventGetIntegerValueField(event, Quartz.kCGMouseEventButtonNumber)
            own_bit = 0
        else:
            kind = "key"
            code = Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventKeycode)
            own_bit = _MODIFIER_BITS.get(code, 0)
            if event_type == Quartz.kCGEventFlagsChanged:
                if not own_bit:
                    return False  # for example Caps Lock
                is_down = bool(flags & own_bit)
            else:
                is_down = event_type == Quartz.kCGEventKeyDown
                repeat = is_down and bool(
                    Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventAutorepeat))
        # The OS sets the Fn flag on arrow and function keys too, so that flag does not count as "held".
        # A physical Fn suppressed during registration is counted by HookLogic.
        held = bool(flags & _HELD_MASK & ~(0 if code == _FN else own_bit))
        label = keynames.mouse_label if kind == "mouse" else keynames.key_label
        suppress, press, raw = self._logic.handle(
            kind, code, is_down, lambda: self._front_pid, lambda: held, lambda: label(code), repeat=repeat)
        if press is not None:
            point = Quartz.CGEventGetLocation(event)
            self._on_press(Press(press, self._front_pid, (point.x, point.y), datetime.now()))
        if raw is not None:
            self._on_register(raw)
        return suppress
