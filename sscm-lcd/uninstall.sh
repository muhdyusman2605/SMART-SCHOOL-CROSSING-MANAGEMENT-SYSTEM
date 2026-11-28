#!/bin/bash
# Buang SSCM LCD sepenuhnya (program lain tak terkesan)
if [ "$EUID" -ne 0 ]; then
  echo "Jalankan dengan sudo: sudo bash $0"
  exit 1
fi

systemctl disable --now sscm-lcd 2>/dev/null || true
rm -f /etc/systemd/system/sscm-lcd.service
rm -rf /opt/sscm-lcd
systemctl daemon-reload
echo "SSCM LCD dibuang."
