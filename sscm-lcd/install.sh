#!/bin/bash
# SSCM LCD installer untuk Raspberry Pi
# Pasang dalam folder berasingan (/opt/sscm-lcd) + venv sendiri + service sendiri.
# Program lain tak disentuh.
#
# Guna:
#   sudo bash install.sh          # LCD sahaja (default)
#   sudo bash install.sh lcd      # LCD sahaja
#   sudo bash install.sh buzzer   # LCD + relay/buzzer

set -e

MODE="${1:-lcd}"
APP_DIR="/opt/sscm-lcd"
SRC_DIR="$(cd "$(dirname "$0")" && pwd)/src"

if [ "$EUID" -ne 0 ]; then
  echo "Jalankan dengan sudo: sudo bash $0 [lcd|buzzer]"
  exit 1
fi

case "$MODE" in
  lcd)    SCRIPT="sscm_lcd_only.py";   DESC="SSCM LCD - System Running" ;;
  buzzer) SCRIPT="sscm_lcd_buzzer.py"; DESC="SSCM LCD - System Running + Buzzer" ;;
  *) echo "Mode tak sah: $MODE (guna lcd atau buzzer)"; exit 1 ;;
esac

if [ ! -f "$SRC_DIR/$SCRIPT" ]; then
  echo "$SCRIPT tak jumpa dalam $SRC_DIR"
  exit 1
fi

# Pastikan I2C aktif
if command -v raspi-config >/dev/null 2>&1; then
  raspi-config nonint do_i2c 0 || true
fi

mkdir -p "$APP_DIR"
cp "$SRC_DIR/$SCRIPT" "$APP_DIR/$SCRIPT"

python3 -m venv --system-site-packages "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install RPLCD smbus2

cat > /etc/systemd/system/sscm-lcd.service <<EOF
[Unit]
Description=$DESC
After=multi-user.target

[Service]
ExecStart=$APP_DIR/venv/bin/python3 $APP_DIR/$SCRIPT
Restart=always
RestartSec=3
User=root

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now sscm-lcd

echo
echo "Siap (mod: $MODE)."
echo "Semak status : systemctl status sscm-lcd"
echo "Buang        : sudo bash uninstall.sh"
