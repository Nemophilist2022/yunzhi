#!/usr/bin/env sh
set -eu

PREFIX="${PREFIX:-/usr/local}"
CONFIG_DIR="${CONFIG_DIR:-/etc/contprof}"
STATE_DIR="${STATE_DIR:-/var/lib/contprof}"
LOG_DIR="${LOG_DIR:-/var/log/contprof}"
SYSTEMD_DIR="${SYSTEMD_DIR:-/etc/systemd/system}"

if [ "$(id -u)" -ne 0 ]; then
  echo "install.sh must run as root" >&2
  exit 1
fi

mkdir -p "$PREFIX/bin" "$PREFIX/lib/contprof" "$CONFIG_DIR" "$STATE_DIR" "$LOG_DIR"
rm -rf "$PREFIX/lib/contprof/contprof"
cp -R contprof "$PREFIX/lib/contprof/"
cp bin/contprof "$PREFIX/bin/contprof"
chmod 0755 "$PREFIX/bin/contprof"

if [ ! -f "$CONFIG_DIR/config.ini" ]; then
  cp packaging/contprof.example.ini "$CONFIG_DIR/config.ini"
fi

if command -v systemctl >/dev/null 2>&1; then
  cp packaging/systemd/contprof.service "$SYSTEMD_DIR/contprof.service"
  systemctl daemon-reload
  echo "installed contprof.service; run: systemctl enable --now contprof"
else
  echo "systemctl not found; service unit was not installed" >&2
fi

echo "installed contprof"
