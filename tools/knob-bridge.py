#!/usr/bin/env python3
"""Turns the two knobs of an SVSE 5 (two USB mice at 1d79:0100) into a virtual two-axis controller.

Interface 1 (X) -> axis X = VOL-L, interface 2 (Y) -> axis Y = VOL-R.
While the bridge runs, the knobs do not move the mouse pointer.
KNOB_STEP: axis steps per encoder pulse (65536 = one full turn in the game).
Needs python3-evdev and write access to /dev/uinput.
"""
import os
import select
import signal
import sys
import time

import evdev
from evdev import AbsInfo, InputDevice, UInput, ecodes as e

STEP = int(os.environ.get("KNOB_STEP", "256"))
WANT = {"input1": (e.REL_X, e.ABS_X), "input2": (e.REL_Y, e.ABS_Y)}


def find():
    out = {}
    for path in evdev.list_devices():
        try:
            d = InputDevice(path)
        except OSError:
            continue
        itf = d.phys.rsplit("/", 1)[-1]
        if (d.info.vendor, d.info.product) == (0x1D79, 0x0100) and itf in WANT:
            out[d.fd] = (d, *WANT[itf])
        else:
            d.close()
    return out


def close_all(devs):
    for d, *_ in devs.values():
        try:
            d.close()
        except OSError:
            pass


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    absinfo = AbsInfo(0, -32768, 32767, 0, 0, 0)
    ui = UInput(
        {
            e.EV_KEY: [e.BTN_TRIGGER, e.BTN_THUMB],
            e.EV_ABS: [(e.ABS_X, absinfo), (e.ABS_Y, absinfo)],
        },
        name="SDVX Knobs", vendor=0x1209, product=0x5D05, version=1,
    )
    pos = {e.ABS_X: 0, e.ABS_Y: 0}

    def nudge(axis):
        # Diagnostics: kill -USR1 (VOL-L) / -USR2 (VOL-R) turns by 1/8
        pos[axis] = (pos[axis] + 8192 + 32768) % 65536 - 32768
        ui.write(e.EV_ABS, axis, pos[axis])
        ui.syn()

    signal.signal(signal.SIGUSR1, lambda *_: nudge(e.ABS_X))
    signal.signal(signal.SIGUSR2, lambda *_: nudge(e.ABS_Y))
    print("knob-bridge: ready, step", STEP, flush=True)
    while True:
        devs = find()
        if len(devs) < 2:
            close_all(devs)
            time.sleep(1)
            continue
        try:
            for d, *_ in devs.values():
                d.grab()
            print("knob-bridge: controller connected", flush=True)
            while True:
                for fd in select.select(list(devs), [], [])[0]:
                    d, rel, axis = devs[fd]
                    delta = sum(ev.value for ev in d.read()
                                if ev.type == e.EV_REL and ev.code == rel)
                    if delta:
                        pos[axis] = (pos[axis] + delta * STEP + 32768) % 65536 - 32768
                        ui.write(e.EV_ABS, axis, pos[axis])
                        ui.syn()
        except OSError as err:
            print("knob-bridge: controller gone,", err, flush=True)
            close_all(devs)
            time.sleep(1)


main()
