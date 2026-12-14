#!/usr/bin/env python3
"""Auto re-pair a Bluetooth mouse that changes its address every time it is
switched back to this machine (e.g. Logitech M550 with Easy-Switch).

The mouse comes back as a brand new, unpaired LE device, so BlueZ can't
reconnect to the old bond. This daemon watches BlueZ and, whenever a device
with the target name shows up unpaired, it pairs + trusts + connects it, then
removes the stale bonds left behind by earlier addresses.

Discovery (scanning) only runs while the mouse is NOT connected.
"""
import os
import sys
import time

import dbus
import dbus.mainloop.glib
from gi.repository import GLib

TARGET_NAME = os.environ.get("BT_MOUSE_NAME", "Logi M550 L")
RETRY_SECONDS = 4

BUS = "org.bluez"
OM = "org.freedesktop.DBus.ObjectManager"
PROPS = "org.freedesktop.DBus.Properties"
DEV = "org.bluez.Device1"
ADAPTER = "org.bluez.Adapter1"


def log(msg):
    print(msg, flush=True)


class AutoPair:
    def __init__(self):
        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
        self.bus = dbus.SystemBus()
        self.discovering = False
        self.busy = set()          # paths with a pair/connect in flight
        self.last_try = {}         # path -> monotonic time of last attempt
        self.pending = False

        self.bus.add_signal_receiver(
            self.schedule, dbus_interface=OM, signal_name="InterfacesAdded",
            bus_name=BUS)
        self.bus.add_signal_receiver(
            self.schedule, dbus_interface=OM, signal_name="InterfacesRemoved",
            bus_name=BUS)
        self.bus.add_signal_receiver(
            self.schedule, dbus_interface=PROPS, signal_name="PropertiesChanged",
            bus_name=BUS, path_keyword=None)
        self.schedule()

    # ---- helpers -------------------------------------------------------
    def objects(self):
        om = dbus.Interface(self.bus.get_object(BUS, "/"), OM)
        return om.GetManagedObjects()

    def adapter_path(self, objs):
        for path, ifaces in objs.items():
            if ADAPTER in ifaces:
                return path
        return None

    def mice(self, objs):
        out = {}
        for path, ifaces in objs.items():
            d = ifaces.get(DEV)
            if d is None:
                continue
            name = str(d.get("Name", d.get("Alias", "")))
            if name == TARGET_NAME:
                out[str(path)] = d
        return out

    # ---- main logic ----------------------------------------------------
    def schedule(self, *args, **kwargs):
        if not self.pending:
            self.pending = True
            GLib.timeout_add(300, self._run)

    def _run(self):
        self.pending = False
        try:
            self.reconcile()
        except dbus.DBusException as e:
            log(f"dbus error: {e}")
        return False

    def reconcile(self):
        objs = self.objects()
        adapter = self.adapter_path(objs)
        if adapter is None:
            return
        mice = self.mice(objs)
        connected = [p for p, d in mice.items() if d.get("Connected", False)]

        if connected:
            self.set_discovery(adapter, False)
            keep = connected[0]
            for path, d in mice.items():
                if path != keep and path not in self.busy:
                    log(f"removing stale device {d.get('Address')}")
                    self.remove(adapter, path)
            return

        self.set_discovery(adapter, True)
        now = time.monotonic()
        for path, d in mice.items():
            if path in self.busy:
                continue
            if now - self.last_try.get(path, 0) < RETRY_SECONDS:
                continue
            if not d.get("Paired", False):
                # Only act on devices currently visible (RSSI present).
                if "RSSI" not in d:
                    continue
                self.last_try[path] = now
                self.pair(path, d)
            # Paired-but-disconnected entries are stale bonds (the mouse
            # uses a new address each time); they are removed once the
            # new one is connected.

    def set_discovery(self, adapter, on):
        if on == self.discovering:
            return
        a = dbus.Interface(self.bus.get_object(BUS, adapter), ADAPTER)
        try:
            if on:
                a.SetDiscoveryFilter({"Transport": "le"})
                a.StartDiscovery()
                log("discovery on")
            else:
                a.StopDiscovery()
                log("discovery off")
            self.discovering = on
        except dbus.DBusException as e:
            msg = str(e)
            if "InProgress" in msg or "Already" in msg:
                self.discovering = on
            elif "NotReady" in msg or "No discovery started" in msg:
                self.discovering = on
            else:
                log(f"discovery error: {e}")

    def remove(self, adapter, path):
        a = dbus.Interface(self.bus.get_object(BUS, adapter), ADAPTER)
        try:
            a.RemoveDevice(path)
        except dbus.DBusException as e:
            log(f"remove failed: {e}")

    def pair(self, path, d):
        addr = d.get("Address")
        log(f"pairing {addr}")
        self.busy.add(path)
        dev = dbus.Interface(self.bus.get_object(BUS, path), DEV)

        def ok():
            log(f"paired {addr}")
            props = dbus.Interface(self.bus.get_object(BUS, path), PROPS)
            try:
                props.Set(DEV, "Trusted", dbus.Boolean(True))
            except dbus.DBusException as e:
                log(f"trust failed: {e}")
            self.busy.discard(path)
            self.connect(path, d)

        def err(e):
            log(f"pair failed for {addr}: {e}")
            self.busy.discard(path)
            self.schedule()

        dev.Pair(reply_handler=ok, error_handler=err, timeout=40)

    def connect(self, path, d):
        addr = d.get("Address")
        log(f"connecting {addr}")
        self.busy.add(path)
        dev = dbus.Interface(self.bus.get_object(BUS, path), DEV)

        def ok():
            log(f"connected {addr}")
            self.busy.discard(path)
            self.schedule()

        def err(e):
            log(f"connect failed for {addr}: {e}")
            self.busy.discard(path)
            self.schedule()

        dev.Connect(reply_handler=ok, error_handler=err, timeout=30)


def main():
    AutoPair()
    log(f"watching for '{TARGET_NAME}'")
    GLib.MainLoop().run()


if __name__ == "__main__":
    sys.exit(main())
