#!/usr/bin/env python3
"""
SSCM System - LCD 16x2 I2C sahaja (tanpa buzzer/relay)
Raspberry Pi 4

WIRING LCD I2C:
    VCC -> Pin 2 (5V)
    GND -> Pin 6
    SDA -> Pin 3 (GPIO2)
    SCL -> Pin 5 (GPIO3)

UJI:
    python3 sscm_lcd_only.py --test

PAPAR ERROR DI LCD (pilihan, tanpa bunyi):
    echo "Sensor putus" > /tmp/sscm_error     # LCD papar error
    rm /tmp/sscm_error                         # LCD balik "Running"
"""

import os
import signal
import sys
import time

from RPLCD.i2c import CharLCD

# ---------------- TETAPAN ----------------
I2C_ADDRESS = 0x27          # tukar ke 0x3F jika i2cdetect tunjuk 3f
ERROR_FLAG_FILE = "/tmp/sscm_error"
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


def shutdown(*_):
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


def get_error():
    if os.path.exists(ERROR_FLAG_FILE):
        try:
            with open(ERROR_FLAG_FILE) as f:
                msg = f.read().strip()
        except Exception:
            msg = ""
        return msg or "Unknown error"
    return None


def main():
    lcd.clear()
    lcd.backlight_enabled = True
    show("SSCM System", "Running")

    in_error = False
    heartbeat = False

    while True:
        err = get_error()
        if err:
            in_error = True
            show("SSCM ERROR!", err)
        else:
            if in_error:
                in_error = False
                lcd.clear()
                show("SSCM System", "Running")
            heartbeat = not heartbeat
            lcd.cursor_pos = (1, 15)
            lcd.write_string("." if heartbeat else " ")
        time.sleep(1)


if __name__ == "__main__":
    if "--test" in sys.argv:
        lcd.clear()
        lcd.backlight_enabled = True
        show("SSCM TEST", "LCD OK")
        time.sleep(3)
        shutdown()
    else:
        main()
