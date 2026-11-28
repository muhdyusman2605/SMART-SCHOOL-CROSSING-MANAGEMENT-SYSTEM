# SOUND FIX

Pembetulan suara untuk **Smart School Crossing Management System (SSCM v14)** pada Raspberry Pi.

## Masalah

Suara tidak keluar langsung. Ujian `aplay` dan `speaker-test` memberi ralat:

```
aplay: main:850: audio open error: Unknown error 524
Playback open error: -524,Unknown error 524
```

Fail suara di `~/sscm/voice/` lengkap (enam fail), jadi masalahnya bukan di fail.

## Punca

Peranti audio *default* menunjuk ke output HDMI (card 0) yang tidak disambung ke monitor, jadi tidak boleh dibuka. Output sebenar yang digunakan ialah **Headphones (card 2, jek 3.5mm)**.

Senarai peranti (`aplay -l`):

| Card | Peranti |
|------|---------|
| 0 | vc4-hdmi-0 |
| 1 | vc4-hdmi-1 |
| 2 | bcm2835 Headphones (jek 3.5mm) |

## Penyelesaian

### 1. Uji terus ke card 2

```bash
aplay -D plughw:2,0 ~/sscm/voice/request.wav
```

### 2. Tetapkan card 2 sebagai default

```bash
printf 'defaults.pcm.card 2\ndefaults.ctl.card 2\n' > ~/.asoundrc
sudo cp ~/.asoundrc /etc/asound.conf
```

`/etc/asound.conf` terpakai untuk semua pengguna, termasuk service systemd.

### 3. Simpan volume

```bash
alsamixer -c 2      # naikkan volume, tekan M jika tertulis MM
sudo alsactl store
```

### 4. Auto-mula bersama audio (systemd)

```bash
sudo tee /etc/systemd/system/sscm.service >/dev/null <<EOF
[Unit]
Description=SSCM v14
After=network.target sound.target

[Service]
Type=simple
User=$USER
SupplementaryGroups=audio
WorkingDirectory=/home/$USER/sscm
ExecStartPre=/bin/sleep 5
ExecStart=/home/$USER/sscm/run_sscm.sh
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now sscm
```

`SupplementaryGroups=audio` membenarkan service guna kad bunyi, dan `sleep 5` memberi masa kad bunyi siap sebelum program mula.

### 5. Uji

```bash
pkill -f sscm_v14.py
~/sscm/run_sscm.sh --test-voice
sudo reboot
```

Selepas reboot, program mula sendiri dan suara keluar.

## Penyelesaian masalah

- Fail MP3/OGG tidak berbunyi: `sudo apt install -y mpg123`
- Semak log service: `journalctl -u sscm -b | tail -20`
- Jika jalan manual berbunyi tetapi senyap sebagai service, guna autostart desktop:
  ```bash
  sudo systemctl disable --now sscm
  mkdir -p ~/.config/autostart
  printf '[Desktop Entry]\nType=Application\nName=SSCM\nExec=/home/%s/sscm/run_sscm.sh\n' "$USER" > ~/.config/autostart/sscm.desktop
  ```
- Hentikan auto-mula: `sudo systemctl disable --now sscm`
