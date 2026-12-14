#!/usr/bin/env bash
# Install bt-mouse-autopair as a systemd *user* service (no root needed).
# Usage: ./install.sh ["Device Name"]
set -euo pipefail
cd "$(dirname "$0")"

NAME="${1:-}"
python3 -c "import dbus, gi" 2>/dev/null || {
  echo "Missing python deps. On Debian/Ubuntu: sudo apt install python3-dbus python3-gi" >&2
  exit 1
}

install -Dm755 bt-mouse-autopair.py "$HOME/.local/bin/bt-mouse-autopair.py"
install -Dm644 systemd/bt-mouse-autopair.service \
  "$HOME/.config/systemd/user/bt-mouse-autopair.service"

if [[ -n "$NAME" ]]; then
  sed -i "s|^# Environment=BT_MOUSE_NAME=.*|Environment=BT_MOUSE_NAME=$NAME|" \
    "$HOME/.config/systemd/user/bt-mouse-autopair.service"
fi

systemctl --user daemon-reload
systemctl --user enable --now bt-mouse-autopair.service
echo "Installed. Logs: journalctl --user -u bt-mouse-autopair -f"
