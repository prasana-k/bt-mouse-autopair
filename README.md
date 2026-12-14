# bt-mouse-autopair

Auto re-pair a Bluetooth LE mouse on Linux that shows up with a **new address every time you switch it back** to your machine (e.g. a Logitech M550/M650 with an Easy-Switch button shared between a laptop and a PC).

## The problem

When you flip the mouse to another computer and back, it re-enters pairing mode with a fresh random address. BlueZ sees a brand-new, unpaired device, so it cannot reconnect to the old bond. You end up opening Bluetooth settings and pairing again, and your device list fills up with stale `Logi M550 L` entries (`…:66`, `…:67`, `…:68`, ...).

## What this does

A tiny user-level systemd service that watches BlueZ over D-Bus and, when a device with the configured name appears unpaired:

1. pairs it (Just Works),
2. marks it trusted,
3. connects it,
4. removes the stale bonds from earlier addresses.

It only scans while the mouse is disconnected, so there is no constant background discovery. Typical reconnect time after switching back is a few seconds.

## Requirements

- Linux with BlueZ (tested on Ubuntu, BlueZ 5.85)
- Python 3 with `python3-dbus` and `python3-gi`
  (`sudo apt install python3-dbus python3-gi`)
- systemd user session

## Install

```bash
git clone https://github.com/prasana-k/bt-mouse-autopair.git
cd bt-mouse-autopair
./install.sh                 # defaults to "Logi M550 L"
./install.sh "My Mouse Name" # or pass your device name
```

Find your device name with `bluetoothctl devices`.

## Use

Just press the Easy-Switch button to move the mouse back to this computer and wait a few seconds.

```bash
journalctl --user -u bt-mouse-autopair -f   # watch it work
```

## Uninstall

```bash
./uninstall.sh
```

## Notes and caveats

- Devices are matched **by name**. The service deletes other *paired, disconnected* devices with the same name, so don't use it if you own two identical mice that you want paired at once.
- Pairing is unattended Just Works. Only use it with a name you trust, since any nearby device advertising that name in pairing mode would be paired.
- Only the BlueZ stack is supported. Mice that keep a stable address do not need this.

## License

MIT
