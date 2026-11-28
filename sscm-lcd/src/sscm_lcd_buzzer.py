#!/usr/bin/env python3
"""
SSCM System - LCD 16x2 I2C + Buzzer (melalui relay) alarm error
Raspberry Pi 4

WIRING
------
LCD I2C:
    VCC -> Pin 2 (5V)
    GND -> Pin 6
    SDA -> Pin 3 (GPIO2)
    SCL -> Pin 5 (GPIO3)

Relay (modul 1 channel):
    VCC -> Pin 4 (5V)
    GND -> Pin 14 (GND)
    IN  -> Pin 13 (GPIO27)

Buzzer (bekalan luar sendiri):
    Bekalan +  -> COM relay
    NO relay   -> Buzzer +
    Buzzer -   -> Bekalan -

PEMASANGAN (guna install_sscm_lcd.sh)
    sudo bash install_sscm_lcd.sh

UJI WIRING (tanpa tunggu error):
    python3 sscm_lcd_buzzer.py --test

TRIGGER ERROR DARI PROGRAM SSCM ASAL:
    echo "Sensor putus" > /tmp/sscm_error     # alarm bunyi
    rm /tmp/sscm_error                         # alarm berhenti

ERROR AUTOMATIK:
    - Suhu CPU >= CPU_TEMP_LIMIT
"""

import os
import signal
import sys
import time

from gpiozero import OutputDevice
from RPLCD.i2c import CharLCD

# ---------------- TETAPAN ----------------
I2C_ADDRESS = 0x27          # tukar ke 0x3F jika i2cdetect tunjuk 3f
RELAY_PIN = 27              # GPIO27 = Pin 13
RELAY_ACTIVE_LOW = True     # True = relay ON bila pin LOW (kebanyakan modul biru)
                            # tukar False jika relay terbalik
ERROR_FLAG_FILE = "/tmp/sscm_error"
CPU_TEMP_LIMIT = 75.0       # darjah Celsius
BEEP_ON_SEC = 1.0           # bunyi 1 saat
BEEP_OFF_SEC = 1.0          # senyap 1 saat (jangan terlalu laju, relay cepat rosak)
# -----------------------------------------

lcd = CharLCD(
    i2c_expander="PCF8574",
    address=I2C_ADDRESS,
    port=1,
    cols=16,
    rows=2,
    charmap="A02",
    auto_linebreaks=False,
)

relay = OutputDevice(
    RELAY_PIN,
    active_high=not RELAY_ACTIVE_LOW,
    initial_value=False,
)


def shutdown(*_):
    relay.off()
    lcd.clear()
    lcd.backlight_enabled = False
    sys.exit(0)


signal.signal(signal.SIGTERM, shutdown)
signal.signal(signal.SIGINT, shutdown)


def show(line1, line2):
    lcd.cursor_pos = (0, 0)
    lcd.write_string(line1[:16].center(16))
    lcd.cursor_pos = (1, 0)
    lcd.write_string(line2[:16].center(16))


def show_running():
    show("SSCM System", "Running")


def cpu_temp():
    try:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            return int(f.read()) / 1000.0
    except Exception:
        return 0.0


def check_error():
    """Pulangkan mesej error (str) atau None jika okay."""
    if os.path.exists(ERROR_FLAG_FILE):
        try:
            with open(ERROR_FLAG_FILE) as f:
                msg = f.read().strip()
        except Exception:
            msg = ""
        return msg or "Unknown error"
    t = cpu_temp()
    if t >= CPU_TEMP_LIMIT:
        return f"CPU panas {t:.0f}C"
    return None


def run_test():
    """Uji LCD dan relay/buzzer semasa wiring."""
    lcd.clear()
    lcd.backlight_enabled = True
    show("SSCM TEST", "LCD OK")
    time.sleep(2)
    for i in range(3):
        show("SSCM TEST", f"Relay {i + 1}/3")
        relay.on()
        time.sleep(1)
        relay.off()
        time.sleep(1)
    show("SSCM TEST", "Siap")
    time.sleep(2)
    shutdown()


def main():
    lcd.clear()
    lcd.backlight_enabled = True
    show_running()

    in_error = False
    last_toggle = 0.0
    buzzing = False
    heartbeat = False
    last_hb = 0.0

    while True:
        err = check_error()
        now = time.monotonic()

        if err:
            if not in_error:
                in_error = True
                show("SSCM ERROR!", err)
            else:
                # mesej boleh berubah (contoh suhu)
                show("SSCM ERROR!", err)

            interval = BEEP_ON_SEC if buzzing else BEEP_OFF_SEC
            if now - last_toggle >= interval:
                buzzing = not buzzing
                last_toggle = now
                if buzzing:
                    relay.on()
                else:
                    relay.off()
            time.sleep(0.1)
        else:
            if in_error:
                # baru pulih dari error
                relay.off()
                buzzing = False
                in_error = False
                lcd.clear()
                show_running()

            # titik berkelip tanda sistem hidup
            if now - last_hb >= 1.0:
                heartbeat = not heartbeat
                last_hb = now
                lcd.cursor_pos = (1, 15)
                lcd.write_string("." if heartbeat else " ")
            time.sleep(0.1)


if __name__ == "__main__":
    if "--test" in sys.argv:
        run_test()
    else:
        main()
