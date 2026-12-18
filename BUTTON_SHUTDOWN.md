# Raspberry Pi Shutdown Button

Button fizikal untuk shutdown Raspberry Pi dengan selamat. Tahan button 2 saat, Pi akan shutdown. Auto start masa boot melalui systemd.

## Wiring

| Button | Raspberry Pi |
|--------|--------------|
| Hujung 1 | GPIO27 (pin 13) |
| Hujung 2 | GND (pin 14) |

Tak perlu resistor luar, pull-up dalaman digunakan.

Nak guna pin lain? Tukar `PIN = 27` dalam script. Elakkan GPIO2/3 (I2C), GPIO7-11 (SPI) dan GPIO14/15 (UART) kalau modul lain tengah guna.

## Pasang

Copy semua blok ini, paste dalam terminal Pi, tekan Enter:

```bash
sudo mkdir -p /opt/shutdown-button

sudo tee /opt/shutdown-button/shutdown_button.py > /dev/null <<'EOF'
#!/usr/bin/env python3
import subprocess
from signal import pause
from gpiozero import Button

PIN = 27          # GPIO27 (pin 13), GND di pin 14
HOLD_SECONDS = 2  # tahan 2 saat untuk shutdown

def shutdown():
    subprocess.run(["systemctl", "poweroff"], check=False)

btn = Button(PIN, pull_up=True, hold_time=HOLD_SECONDS, bounce_time=0.05)
btn.when_held = shutdown
pause()
EOF

sudo tee /etc/systemd/system/shutdown-button.service > /dev/null <<'EOF'
[Unit]
Description=GPIO shutdown button

[Service]
ExecStart=/usr/bin/python3 /opt/shutdown-button/shutdown_button.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now shutdown-button
systemctl status shutdown-button --no-pager
```

Kalau berjaya, status tunjuk `active (running)`.

## Troubleshooting

Kalau ada error pasal `gpiozero`:

```bash
sudo apt install -y python3-gpiozero
sudo systemctl restart shutdown-button
```

Tengok log:

```bash
journalctl -u shutdown-button -f
```

## Tukar pin atau masa tahan

```bash
sudo nano /opt/shutdown-button/shutdown_button.py
sudo systemctl restart shutdown-button
```

## Nak hidupkan balik Pi

Button ni cuma untuk shutdown. Untuk on semula, cabut dan pasang balik kabel power (atau guna suis inline pada kabel power). Pi 5 ada butang power built-in.

Hanya GPIO3 (pin 5) boleh bangunkan Pi dari halt, tapi pin tu juga I2C SCL. Kalau LCD atau modul I2C dah guna, tak boleh kongsi.

## Buang

```bash
sudo systemctl disable --now shutdown-button
sudo rm /etc/systemd/system/shutdown-button.service
sudo rm -r /opt/shutdown-button
sudo systemctl daemon-reload
```

## Lesen

MIT
