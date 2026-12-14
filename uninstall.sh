#!/usr/bin/env bash
set -euo pipefail
systemctl --user disable --now bt-mouse-autopair.service 2>/dev/null || true
rm -f "$HOME/.config/systemd/user/bt-mouse-autopair.service" \
      "$HOME/.local/bin/bt-mouse-autopair.py"
systemctl --user daemon-reload
echo "Removed."
