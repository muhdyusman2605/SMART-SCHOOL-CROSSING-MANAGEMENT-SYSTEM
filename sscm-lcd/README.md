# SSCM LCD (Smart School Crossing Management System)

Papar **"SSCM System / Running"** pada LCD 16x2 (I2C) bila Raspberry Pi 4 hidup. Ada pilihan buzzer (melalui relay) untuk alarm error.

Dipasang berasingan (`/opt/sscm-lcd`, venv sendiri, service `sscm-lcd`), jadi program lain pada Pi tak terganggu.

## Perkakasan

- Raspberry Pi 4
- LCD 16x2 dengan modul I2C (PCF8574, alamat biasa `0x27` atau `0x3F`)
- *(Pilihan)* Modul relay 1 channel + buzzer dengan bekalan sendiri

## Wiring

**LCD I2C**

| LCD | Pi |
|---|---|
| VCC | Pin 2 (5V) |
| GND | Pin 6 |
| SDA | Pin 3 (GPIO2) |
| SCL | Pin 5 (GPIO3) |

**Relay + buzzer (mod `buzzer` sahaja)**

| Dari | Ke |
|---|---|
| Relay VCC | Pin 4 (5V) |
| Relay GND | Pin 14 (GND) |
| Relay IN | Pin 13 (GPIO27) |
| Bekalan buzzer `+` | COM relay |
| NO relay | Buzzer `+` |
| Buzzer `-` | Bekalan `-` |

> Pin relay boleh ditukar melalui `RELAY_PIN` dalam `src/sscm_lcd_buzzer.py`. Jangan guna GPIO2/GPIO3 (dipakai I2C).

## Pasang

```bash
git clone https://github.com/muhdyusman2605/SMART-SCHOOL-CROSSING-MANAGEMENT-SYSTEM.git
cd SMART-SCHOOL-CROSSING-MANAGEMENT-SYSTEM/sscm-lcd

sudo raspi-config        # Interface Options -> I2C -> Enable (kalau belum)
i2cdetect -y 1           # semak alamat LCD (27 atau 3f)

sudo bash install.sh           # LCD sahaja
# atau
sudo bash install.sh buzzer    # LCD + buzzer
```

Kalau `i2cdetect` tunjuk `3f`, tukar `I2C_ADDRESS = 0x3F` dalam skrip dalam `src/` sebelum pasang.

Pi perlukan internet semasa pasang (untuk `pip install RPLCD smbus2`).

## Guna

```bash
systemctl status sscm-lcd          # semak status
sudo systemctl restart sscm-lcd    # mulakan semula
sudo systemctl stop sscm-lcd       # matikan sementara
```

### Papar / bunyikan error

Program SSCM lain boleh trigger error dengan fail flag:

```bash
echo "Sensor putus" | sudo tee /tmp/sscm_error   # LCD papar error (mod buzzer: relay bunyi)
sudo rm /tmp/sscm_error                           # balik normal
```

Mod `buzzer` juga trigger alarm automatik bila suhu CPU >= 75°C (`CPU_TEMP_LIMIT`).

### Uji wiring

```bash
sudo systemctl stop sscm-lcd
/opt/sscm-lcd/venv/bin/python3 /opt/sscm-lcd/sscm_lcd_only.py --test      # mod lcd
/opt/sscm-lcd/venv/bin/python3 /opt/sscm-lcd/sscm_lcd_buzzer.py --test    # mod buzzer
sudo systemctl start sscm-lcd
```

## Masalah biasa

| Masalah | Penyelesaian |
|---|---|
| Tak auto-start | `systemctl is-enabled sscm-lcd` -> kalau `disabled`: `sudo systemctl enable --now sscm-lcd` |
| `No module named RPLCD` | `sudo /opt/sscm-lcd/venv/bin/pip install RPLCD smbus2` lepas tu restart service |
| LCD hidup tapi kosong / kotak-kotak | Pusing skru kontras di belakang modul I2C |
| `Remote I/O error` | Semak wire SDA/SCL, pastikan I2C enable dan alamat betul |
| Relay terbalik (bunyi bila tiada error) | `RELAY_ACTIVE_LOW = False` dalam skrip |

## Buang

```bash
sudo bash uninstall.sh
```

## Struktur

```
sscm-lcd/
├── install.sh
├── uninstall.sh
├── README.md
└── src/
    ├── sscm_lcd_only.py      # LCD sahaja
    └── sscm_lcd_buzzer.py    # LCD + relay/buzzer
```
