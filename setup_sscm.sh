#!/usr/bin/env bash
# ============================================================
# setup_sscm.sh - Pasang SSCM pada Raspberry Pi OS 64-bit
# TANPA --break-system-packages. Sistem Pi tidak diubah.
#
#  - Python sistem 3.9-3.12 : venv biasa (--system-site-packages)
#  - Python sistem 3.13+    : Python 3.12 dipasang dalam ~/.local melalui 'uv'
#    (mediapipe 0.10.18 - versi yang berfungsi pada Pi 4 - tiada untuk 3.13+;
#     mediapipe 1.x menyebabkan 'Illegal instruction' pada Pi 4)
#
# Guna:   bash setup_sscm.sh              (pasang sahaja)
#         bash setup_sscm.sh --autostart  (pasang + auto-mula bila Pi hidup)
# Letak sscm_v14.py dan make_voice.py dalam folder yang SAMA dengan fail ini.
# ============================================================
set -euo pipefail

APP_DIR="$HOME/sscm"
VENV="$HOME/sscm-env"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AUTOSTART=0
[[ "${1:-}" == "--autostart" ]] && AUTOSTART=1

say() { echo -e "\n\033[1;36m==> $*\033[0m"; }
die() { echo -e "\n\033[1;31mRALAT: $*\033[0m"; exit 1; }

[[ "$(uname -m)" == "aarch64" ]] || die "OS mesti 64-bit (aarch64), sekarang: $(uname -m). Pasang Raspberry Pi OS 64-bit."
[[ -f "$SRC/sscm_v14.py" || -f "$APP_DIR/sscm_v14.py" ]] || die "sscm_v14.py tiada. Letak ia sebelah setup_sscm.sh, kemudian jalankan semula."

PYV="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
USE_UV=0
case "$PYV" in 3.9|3.10|3.11|3.12) ;; *) USE_UV=1 ;; esac
echo "Python sistem: $PYV  ->  $([[ $USE_UV -eq 1 ]] && echo 'guna Python 3.12 melalui uv' || echo 'guna venv biasa')"

say "1/5 Pasang pakej sistem (apt)"
sudo apt update
sudo apt install -y curl python3-full python3-venv python3-tk python3-pil.imagetk \
  python3-rpi.gpio espeak-ng alsa-utils mpg123

say "2/5 Sediakan folder $APP_DIR"
mkdir -p "$APP_DIR"
for f in sscm_v14.py make_voice.py; do
  if [[ -f "$SRC/$f" && "$SRC/$f" != "$APP_DIR/$f" ]]; then cp -f "$SRC/$f" "$APP_DIR/$f"; fi
done
[[ -d "$SRC/voice" && "$SRC/voice" != "$APP_DIR/voice" ]] && cp -rf "$SRC/voice" "$APP_DIR/" || true

say "3/5 Buat venv ($VENV) dan pasang MediaPipe 0.10.18"
rm -rf "$VENV"
if [[ $USE_UV -eq 0 ]]; then
  python3 -m venv --system-site-packages "$VENV"
  "$VENV/bin/pip" install --upgrade pip
  "$VENV/bin/pip" install "mediapipe==0.10.18"
else
  export PATH="$HOME/.local/bin:$PATH"
  if ! command -v uv >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
  fi
  uv python install 3.12
  uv venv --python 3.12 "$VENV"
  uv pip install --python "$VENV/bin/python" "mediapipe==0.10.18" "numpy<2" pillow
  # GPIO: pilihan. Jika gagal, SSCM guna arahan 'pinctrl' (sedia ada pada Pi OS).
  uv pip install --python "$VENV/bin/python" RPi.GPIO \
    || uv pip install --python "$VENV/bin/python" rpi-lgpio \
    || echo "RPi.GPIO tidak dipasang - SSCM akan guna 'pinctrl'."
fi
"$VENV/bin/python" -c "import tkinter, PIL.ImageTk, cv2, numpy, mediapipe; print('Modul asas OK')" \
  || die "Modul asas gagal diimport dalam venv. Salin mesej ralat di atas kepada saya."

say "4/5 Kebenaran + pelancar"
sudo usermod -aG video,gpio,audio "$USER" || true
cat > "$APP_DIR/run_sscm.sh" <<'LAUNCH'
#!/usr/bin/env bash
cd "$(dirname "$0")"
export DISPLAY="${DISPLAY:-:0}"
exec "$HOME/sscm-env/bin/python" sscm_v14.py "$@"
LAUNCH
chmod +x "$APP_DIR/run_sscm.sh"

if [[ $AUTOSTART -eq 1 ]]; then
  mkdir -p "$HOME/.config/autostart"
  cat > "$HOME/.config/autostart/sscm.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=SSCM
Exec=$APP_DIR/run_sscm.sh
X-GNOME-Autostart-enabled=true
DESK
  echo "Auto-mula dipasang: ~/.config/autostart/sscm.desktop"
fi

say "5/5 Uji MediaPipe (muat pustaka natif - perlu internet untuk model ~8 MB)"
"$VENV/bin/python" "$APP_DIR/sscm_v14.py" --check-mediapipe || true

echo -e "\n\033[1;32mSIAP.\033[0m"
echo "  1) Mulakan semula Pi sekali:  sudo reboot   (untuk kumpulan video/gpio/audio)"
echo "  2) Jalankan:                  $APP_DIR/run_sscm.sh"
echo "  3) Uji suara:                 $APP_DIR/run_sscm.sh --test-voice"
