# SSCM-PROJECT-PROGRAM
# SSCM v14 - Smart School Crossing Management

Sistem lintasan pejalan kaki pintar. Pejalan kaki mengangkat **tapak tangan terbuka**
di hadapan kamera. Raspberry Pi mengesannya (MediaPipe) dan menghantar denyutan
**GPIO17** melalui pengasing dan relay ke input permintaan **PLC Omron**. HMI
berjalan sendiri (tanpa butang) dan suara mengumumkan permintaan.

```
Webcam USB --> Raspberry Pi 4 (MediaPipe + HMI Tkinter) --> GPIO17 --> pengasing --> relay 5V --> PLC Omron
                                   |
                                   +--> speaker (suara)
```

## Isi kandungan

1. [Keperluan](#1-keperluan)
2. [Fail yang diperlukan](#2-fail-yang-diperlukan)
3. [Pemasangan (A hingga Z)](#3-pemasangan-a-hingga-z)
4. [Menjalankan program](#4-menjalankan-program)
5. [Pendawaian GPIO17](#5-pendawaian-gpio17-ke-plc)
6. [Tetapan penting](#6-tetapan-penting)
7. [Penyelesaian masalah](#7-penyelesaian-masalah)
8. [Perintah berguna](#8-perintah-berguna)

---

## 1. Keperluan

| Perkara | Spesifikasi |
|---|---|
| Papan | Raspberry Pi 4 Model B (4GB) |
| Sistem pengendalian | Raspberry Pi OS **64-bit** (semak: `uname -m` mesti `aarch64`) |
| Kamera | Webcam USB |
| Audio | Speaker (jack 3.5mm atau USB) |
| Kuasa | Adapter **5V 3A** USB-C |
| Internet | Diperlukan semasa pemasangan (muat turun pakej dan model, sekali sahaja) |

> Bekalan kuasa lemah menyebabkan bunyi tersangkut dan kamera terputus. Semak dengan
> `vcgencmd get_throttled`. Hasil yang baik: `throttled=0x0`.

## 2. Fail yang diperlukan

Letakkan tiga fail ini dalam satu folder pada Pi (contoh `~/Downloads`):

| Fail | Fungsi |
|---|---|
| `setup_sscm_full.sh` | Pemasang automatik (A hingga Z) |
| `sscm_v14.py` | Aturcara utama |
| `make_voice.py` | Penjana suara neural (diperlukan hanya jika guna `--voice`) |

Semak:

```bash
ls ~/Downloads
```

## 3. Pemasangan (A hingga Z)

Gunakan **Terminal pada skrin Pi** (bukan terminal jauh).

### Langkah 1: Jalankan pemasang

Pilih satu:

```bash
cd ~/Downloads

bash setup_sscm_full.sh                                   # pemasangan asas
bash setup_sscm_full.sh --english --voice --autostart     # lengkap
```

| Pilihan | Kesan |
|---|---|
| `--english` | Ayat dan suara espeak dalam bahasa Inggeris |
| `--voice` | Jana 6 fail suara neural (edge-tts) dalam `~/sscm/voice` |
| `--autostart` | SSCM bermula sendiri apabila Pi dihidupkan |
| `--force-program` | Ganti `~/sscm/sscm_v14.py` dengan salinan fail ini |

Pemasang meminta kata laluan `sudo` (tiada apa dipaparkan semasa menaip).
Ia mengambil **10 hingga 30 minit** pada internet yang perlahan. Jika ia berhenti
kerana rangkaian, jalankan **arahan yang sama** semula. Bahagian yang sudah siap tidak diulang.

### Langkah 2: Apa yang pemasang lakukan

| Peringkat | Tindakan |
|---|---|
| 0/10 | Semak OS 64-bit dan fail program |
| 1/10 | Pasang pakej sistem (`python3-tk`, `python3-pil.imagetk`, `python3-rpi.gpio`, `espeak-ng`, `alsa-utils`, `mpg123`) |
| 2/10 | Sediakan folder `~/sscm` dan salin fail |
| 3/10 | Pasang `uv`, **Python 3.12** dan persekitaran maya `~/sscm-env` (MediaPipe 0.10.18, NumPy, Pillow) |
| 4/10 | Uji MediaPipe dan muat turun model gesture (~8 MB) |
| 5/10 | Cipta pelancar `~/sscm/run_sscm.sh` |
| 6/10 | Tambah pengguna ke kumpulan `video`, `gpio`, `audio` |
| 7/10 | Tetapkan speaker sebagai peranti lalai **mengikut nama** dan simpan volume |
| 8/10 | (pilihan) Ayat suara Inggeris |
| 9/10 | (pilihan) Jana suara neural |
| 10/10 | (pilihan) Auto-mula |

> **Kenapa Python 3.12?** MediaPipe 1.x menyebabkan ralat `Illegal instruction` pada
> Raspberry Pi 4 kerana CPUnya tiada arahan AES. Versi `0.10.18` berfungsi.

### Langkah 3: Semak hujung output

Anda mesti nampak:

- `Modul asas OK`
- `MEDIAPIPE OK - MediaPipe 0.10.18 OK (pustaka natif berjaya dimuat)`
- `SIAP`
- `Bekalan kuasa: throttled=0x0`

### Langkah 4: Mulakan semula Pi

```bash
sudo reboot
```

Kumpulan `video`, `gpio` dan `audio` hanya berkuat kuasa selepas permulaan semula.

### Langkah 5: Uji suara

```bash
~/sscm/run_sscm.sh --test-voice
```

Baris pertama output mesti menyebut `6 rakaman sendiri` (jika `--voice` digunakan).
Keenam-enam ayat dimainkan melalui speaker.

## 4. Menjalankan program

```bash
~/sscm/run_sscm.sh
```

HMI terbuka dalam skrin penuh. Gunakan **hanya** `run_sscm.sh` (bukan `python3 sscm_v14.py`),
kerana ia menggunakan Python 3.12 khas dalam `~/sscm-env`.

| Kekunci | Fungsi |
|---|---|
| `Ctrl+Shift+Q` | Keluar (penyelenggaraan) |
| `F11` | Tukar skrin penuh |

**Uji gesture:** angkat tapak tangan terbuka selama **1 saat**.

| Status HMI | Maksud |
|---|---|
| `SEDIA` | Menunggu permintaan |
| `MENGESAN` | Tapak tangan dikesan, mengira 1 saat |
| `DIHANTAR` | Denyutan GPIO17 (0.5 saat) |
| `COOLDOWN` | Menunggu 10 saat sebelum permintaan seterusnya |
| `TIDAK SEDIA` | Kamera terputus atau pengesan bermasalah (output dikunci LOW) |

Sahkan dalam log:

```bash
tail ~/sscm/sscm_events.log
```

Cari baris `Permintaan lintasan #N dihantar ke PLC (GPIO17)`.

## 5. Pendawaian GPIO17 ke PLC

```
GPIO17 (BCM) --> modul pengasing --> relay 5V --> input permintaan PLC Omron
```

> **Amaran keselamatan:** logik Pi ialah **3.3V**. Jangan sambung 24V PLC terus ke GPIO.

**Ujian dahulu dengan LED** (sebelum sambung ke PLC):

1. Sambung LED dengan perintang 330 ohm antara GPIO17 dan GND.
2. Angkat tapak tangan 1 saat. LED mesti menyala **0.5 saat sahaja**.
3. Semasa Pi baru dihidupkan, LED **tidak** boleh menyala.

## 6. Tetapan penting

Boleh diubah di bahagian atas `sscm_v14.py`.

| Pemalar | Nilai lalai | Maksud |
|---|---|---|
| `GPIO_PIN` | `17` | Pin output ke PLC |
| `PULSE_SECONDS` | `0.5` | Tempoh denyutan |
| `STABLE_SECONDS` | `1.0` | Masa tapak tangan mesti ditahan |
| `COOLDOWN_SECONDS` | `10.0` | Jeda antara permintaan |
| `MISS_GRACE_SECONDS` | `0.3` | Toleransi kehilangan pengesanan sekejap |
| `FRAME_WIDTH` x `FRAME_HEIGHT` | `640` x `480` | Resolusi kamera |
| `DETECT_MAX_FPS` | `15` | Had kekerapan pengesanan (jimat CPU) |
| `THERMAL_SOFT` / `THERMAL_HARD` | `70` / `78` C | Suhu untuk kurangkan FPS pengesanan |
| `MIN_HAND_SIZE_PX` | `110` | Saiz tangan minimum (tangan mesti cukup dekat) |

Fail suara sendiri: letak `request`, `wait`, `cross`, `cross_repeat`, `stop`, `fault`
(`.wav` atau `.mp3`) **terus** dalam `~/sscm/voice/`. Fail di situ diutamakan.

## 7. Penyelesaian masalah

| Gejala | Punca | Penyelesaian |
|---|---|---|
| `Illegal instruction` / "compiled with aes enabled" | MediaPipe 1.x tidak serasi dengan Pi 4 | Jalankan semula pemasang (guna MediaPipe 0.10.18 + Python 3.12) |
| `externally-managed-environment` (pip) | Pi OS menyekat pip sistem (PEP 668) | Jangan guna pip sistem. Guna `run_sscm.sh` dan pemasang |
| Muat turun `timeout` | Internet perlahan | Jalankan semula pemasang (sudah guna `UV_HTTP_TIMEOUT=600`) |
| `ModuleNotFoundError: cv2` | Persekitaran `~/sscm-env` kosong atau rosak | Jalankan semula `bash setup_sscm_full.sh` (ia membaiki sendiri) |
| `IndentationError` dalam `sscm_v14.py` | Fail disunting tersilap | Pemasang menggantikan dengan salinan bersih (lama: `sscm_v14.py.rosak`) |
| `aplay: audio open error 524` | Peranti audio lalai salah (biasanya HDMI) | Cucuk speaker, jalankan semula pemasang. Atau: `CARD=NAMA bash setup_sscm_full.sh` |
| Suara hilang selepas restart | Nombor kad audio berubah | Pemasang menetapkan kad mengikut **nama**. Jalankan semula pemasang |
| Bunyi tersangkut | Voltan rendah | Guna adapter 5V 3A. Semak `vcgencmd get_throttled` |
| `SSCM sudah berjalan; keluar` | Salinan lama masih berjalan | `pkill -f sscm_v14.py`, tunggu 2 saat, buka semula |
| HMI tidak terbuka sendiri selepas boot | Auto-mula belum dipasang | `bash setup_sscm_full.sh --autostart`. Matikan Screen Blanking |
| Pengesan "WARNA KULIT" (ketepatan rendah) | MediaPipe tidak boleh digunakan | Semak `~/sscm-env/bin/python ~/sscm/sscm_v14.py --check-mediapipe` |

## 8. Perintah berguna

```bash
~/sscm/run_sscm.sh                                  # jalankan HMI
~/sscm/run_sscm.sh --test-voice                     # uji suara
~/sscm/run_sscm.sh --check-mediapipe                # uji MediaPipe
pkill -f sscm_v14.py; sleep 2; ~/sscm/run_sscm.sh   # mulakan semula program
tail -f ~/sscm/sscm_events.log                      # log peristiwa langsung
vcgencmd get_throttled                              # semak bekalan kuasa
aplay -l                                            # senarai kad audio
mv ~/sscm/voice ~/sscm/voice_off                    # batalkan suara neural
```

**Lokasi fail:**

| Laluan | Kandungan |
|---|---|
| `~/sscm/` | Program, pelancar, log, kiraan (`sscm_state.json`) |
| `~/sscm/voice/` | Fail suara sendiri (pilihan) |
| `~/sscm-env/` | Python 3.12 dan pustaka |
| `~/.asoundrc` | Tetapan audio lalai |
| `~/.config/autostart/sscm.desktop` | Auto-mula |

> **Nota:** versi `sscm_v16.py` menambah MQTT (HiveMQ/Node-RED) dan dashboard web.
> Versi v14 tiada MQTT.
