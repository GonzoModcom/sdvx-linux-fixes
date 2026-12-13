#!/usr/bin/env python3
"""Hides the empty "... - Sub Screen" window of EXCEED GEAR in Valkyrie mode when there is no second monitor.

spice2x shows the content as an overlay inside the game. Started by exceed-gear/launch.sh inside gamescope.
Needs python-xlib. Argument: how many seconds to watch for the window (default 120).
"""
import sys
import time
from Xlib import X, display, error

d = display.Display()


def walk(w):
    try:
        kids = w.query_tree().children
    except error.XError:
        return
    for k in kids:
        yield k
        yield from walk(k)


def name(w):
    try:
        p = w.get_full_property(d.intern_atom("_NET_WM_NAME"), X.AnyPropertyType) or w.get_full_property(d.intern_atom("WM_NAME"), X.AnyPropertyType)
        v = p.value if p else b""
        return v.decode("utf-8", "replace") if isinstance(v, bytes) else str(v)
    except error.XError:
        return ""


end = time.time() + float(sys.argv[1] if len(sys.argv) > 1 else 120)
while time.time() < end:
    for w in walk(d.screen().root):
        if name(w).endswith("Sub Screen"):
            try:
                if w.get_attributes().map_state != X.IsUnmapped:
                    w.unmap()
                    d.sync()
                    print("hidden", hex(w.id), flush=True)
            except error.XError:
                pass
    time.sleep(1)
