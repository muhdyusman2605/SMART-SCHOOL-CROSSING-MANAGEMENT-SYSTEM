#!/usr/bin/env python3
# ============================================================
# SSCM - SMART SCHOOL CROSSING MANAGEMENT  (v14 - HMI Industri)
# Raspberry Pi 4 Model B (4GB) + USB Webcam + MediaPipe + Tkinter HMI
# GPIO17 -> Interface Isolation -> Omron PLC Request Input
# ============================================================
#  Baharu dalam v14:
#  - Ujian MediaPipe 2 peringkat: (1) import, (2) MUAT PUSTAKA NATIF. Pada
#    mediapipe 1.x, SIGILL (AES) berlaku semasa pustaka natif dimuat, bukan
#    semasa import. Diuji dalam proses berasingan + cache (mp_probe.json);
#    jika gagal -> fallback, program TIDAK crash.
#  - Python 3.13+ tiada mediapipe 0.10.x: setup_sscm.sh pasang Python 3.12 dalam
#    venv (uv) tanpa mengubah sistem Pi.
#  - GPIO: guna RPi.GPIO jika ada; jika tiada guna 'pinctrl' (sedia ada pada Pi OS).
# Daripada v13:
#  - BAIKI RALAT "compiled with aes enabled / Illegal instruction": MediaPipe
#    1.x dikompil dengan arahan AES yang tiada pada Pi 4. Program kini menguji
#    MediaPipe dalam proses berasingan; jika rosak HMI TIDAK crash, guna
#    fallback warna kulit + mesej jelas. Penyelesaian: pip install "mediapipe==0.10.18"
#  - SUARA pejalan kaki (Bahasa Melayu): permohonan diterima / sila tunggu /
#    sila melintas / isyarat merah. Dirender sekali (cache WAV) -> ringan.
#    SUARA JELAS: jalankan make_voice.py (komputer berinternet) -> suara semula
#    jadi Melayu dalam voice/ ; salin ke Pi. Tanpa itu: espeak-ng yang telah
#    dinormalkan (tiada herotan pada volume 100%), chime perhatian & ulangan.
#  - "Sila melintas" HANYA diumumkan jika isyarat hijau PLC disambung ke
#    GPIO_PED_GREEN_PIN (input). Tanpa input itu, sistem tidak pernah
#    menyuruh pejalan kaki melintas (keselamatan).
#  - Ujian: python3 sscm_v14.py --test-voice | --check-mediapipe
#  Daripada v12:
#  - HMI gaya ISA-101 : latar kelabu neutral, warna HANYA untuk keadaan
#    aktif / tidak normal, status guna teks + lampu (bukan warna sahaja).
#  - Pengurusan alarm gaya ISA-18.2 : 4 keutamaan (KRITIKAL/UTAMA/KECIL/
#    MAKLUMAT), sepanduk alarm, auto-clear bila kembali normal (ALM / RTN).
#  - TANPA BUTANG : auto-mula, auto-sambung kamera, auto-restart pengesan
#    (watchdog), auto-reset gesture, auto-reset kiraan harian pada tengah malam.
#  - Kiosk : skrin penuh + kursor disembunyi pada Raspberry Pi.
#  - Log peristiwa kekal (sscm_events.log, putaran fail) + kiraan permintaan
#    kekal selepas boot (sscm_state.json).
#  - Penyelenggaraan sahaja : Ctrl+Shift+Q = keluar, F11 = skrin penuh.
#  - Semua kod pengesanan v11 (mask muka, jari tepat, thread ringan) dikekalkan.
#
# Pasang (tanpa --break-system-packages, guna venv):
#   sudo apt install -y python3-tk python3-pil.imagetk python3-rpi.gpio espeak-ng alsa-utils
#   python3 -m venv --system-site-packages ~/sscm-env
#   source ~/sscm-env/bin/activate
#   pip install mediapipe          # perlu Raspberry Pi OS 64-bit
# ============================================================

import atexit
import hashlib
import json
import logging
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import tkinter as tk
from collections import Counter, deque
from datetime import datetime, date
from logging.handlers import RotatingFileHandler
from tkinter import messagebox
import cv2
import numpy as np
from PIL import Image, ImageTk

try:
    import fcntl
    HAS_FCNTL = True
except ImportError:
    HAS_FCNTL = False

cv2.setNumThreads(1)

_MP_PROBE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mp_probe.json")
_PROBE_IMPORT = (
    "import numpy as np, mediapipe as mp\n"
    "from mediapipe.tasks.python import vision\n"
    "mp.Image(image_format=mp.ImageFormat.SRGB, data=np.zeros((8, 8, 3), dtype=np.uint8))\n"
)
_PROBE_NATIVE = (
    "import sys, os\n"
    "import numpy as np\n"
    "import mediapipe as mp\n"
    "from mediapipe.tasks import python as mp_python\n"
    "from mediapipe.tasks.python import vision\n"
    "model = sys.argv[1] if len(sys.argv) > 1 else ''\n"
    "if model and os.path.isfile(model):\n"
    "    o = vision.GestureRecognizerOptions(\n"
    "        base_options=mp_python.BaseOptions(model_asset_path=model),\n"
    "        running_mode=vision.RunningMode.IMAGE)\n"
    "    r = vision.GestureRecognizer.create_from_options(o)\n"
    "    r.recognize(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.zeros((96, 96, 3), dtype=np.uint8)))\n"
    "    r.close()\n"
    "else:\n"
    "    try:\n"
    "        from mediapipe.tasks.python.core import mediapipe_c_bindings as b\n"
    "        b.load_shared_library()\n"
    "    except (ImportError, AttributeError, TypeError):\n"
    "        pass\n"
)
MP_NOTE = ""


def _mediapipe_version():
    try:
        from importlib import metadata
        return metadata.version("mediapipe")
    except Exception:
        return None


def _probe_cache(update=None):
    try:
        with open(_MP_PROBE_FILE, encoding="utf-8") as f:
            c = json.load(f)
        if not isinstance(c, dict):
            c = {}
    except Exception:
        c = {}
    if update:
        c.update(update)
        try:
            with open(_MP_PROBE_FILE, "w", encoding="utf-8") as f:
                json.dump(c, f)
        except Exception:
            pass
    return c


def probe_mediapipe(code=None, args=(), tag="import"):
    """Uji MediaPipe dalam proses berasingan. 'Illegal instruction' (SIGILL) mematikan
    proses yang memuatkan pustaka natif dan tidak boleh ditangkap oleh try/except."""
    import platform
    ver = _mediapipe_version()
    if ver is None:
        return False, "MediaPipe tidak dipasang (jalankan setup_sscm.sh)"
    key = f"{tag}|{ver}|py{sys.version_info[0]}.{sys.version_info[1]}|{platform.machine()}"
    hit = _probe_cache().get(key)
    if isinstance(hit, dict) and "ok" in hit:
        return bool(hit["ok"]), hit.get("note", "")
    print(f"Menguji MediaPipe ({tag}) - sekali sahaja, mungkin ambil masa...", flush=True)
    ok, note, definitive = False, "", True
    try:
        r = subprocess.run([sys.executable, "-c", code or _PROBE_IMPORT, *args],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
        if r.returncode == 0:
            ok, note = True, f"MediaPipe {ver} OK"
        elif r.returncode in (-4, 132):
            note = (f"MediaPipe {ver} menyebabkan 'Illegal instruction' (CPU Pi 4 tiada AES). "
                    "Guna Python 3.12 + mediapipe==0.10.18 (jalankan setup_sscm.sh)")
        else:
            note = f"MediaPipe {ver} gagal dimuatkan (kod {r.returncode})"
    except subprocess.TimeoutExpired:
        note, definitive = f"Ujian MediaPipe {ver} tamat masa", False
    except Exception as exc:
        note, definitive = f"Ujian MediaPipe gagal: {exc}", False
    if definitive:
        _probe_cache({key: {"ok": ok, "note": note}})
    return ok, note


MP_OK, MP_NOTE = probe_mediapipe()
mp = None
HAS_MEDIAPIPE = False
if MP_OK:
    try:
        import mediapipe as mp
        HAS_MEDIAPIPE = True
    except Exception as exc:
        mp = None
        MP_NOTE = f"MediaPipe gagal diimport: {exc}"
else:
    print("AMARAN:", MP_NOTE, flush=True)
HAS_TASKS = False
if HAS_MEDIAPIPE:
    try:
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision as mp_vision
        HAS_TASKS = True
    except Exception:
        HAS_TASKS = False
HAS_SOLUTIONS = bool(HAS_MEDIAPIPE and hasattr(mp, "solutions"))


def _is_raspberry_pi():
    try:
        with open("/proc/device-tree/model", "rb") as f:
            return b"Raspberry Pi" in f.read()
    except Exception:
        return False


IS_PI = _is_raspberry_pi()

# ------------------------------------------------------------
# 1. KONFIGURASI
# ------------------------------------------------------------
USE_GPIO = IS_PI               # auto: aktif pada Pi, mati pada komputer riba
GPIO_PIN = 17
PULSE_SECONDS = 0.5
STABLE_SECONDS = 1.0
COOLDOWN_SECONDS = 10.0
MISS_GRACE_SECONDS = 0.3

FULLSCREEN = IS_PI             # kiosk pada Pi
HIDE_CURSOR = IS_PI
CONFIRM_EXIT = True
SITE_NAME = "LINTASAN SEKOLAH"  # dipaparkan pada header

# Kamera
CAMERA_INDEX = 0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480
CAMERA_FPS = 30
CAMERA_TIMEOUT = 2.0
CAMERA_RESTART_SECONDS = 5.0
START_RETRY_SECONDS = 3.0
TARGET_FRAME_MS = 40
MAX_DISPLAY_SCALE = 1.25

# Watchdog pengesan
DETECTOR_FAULT_SECONDS = 3.0     # lapuk selama ini -> alarm
DETECTOR_RESTART_SECONDS = 10.0  # lapuk selama ini -> restart pengesan

# Beban Pi 4
DETECT_WIDTH = 320
DETECT_MAX_FPS = 15
RESULT_MAX_AGE = 0.8
THERMAL_SOFT = 70.0
THERMAL_HARD = 78.0
THROTTLE_FPS_SOFT = 8
THROTTLE_FPS_HARD = 4

# Pengesanan
NUM_HANDS = 1
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(SCRIPT_DIR, "gesture_recognizer.task")
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/"
             "gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task")
LOG_FILE = os.path.join(SCRIPT_DIR, "sscm_events.log")
STATE_FILE = os.path.join(SCRIPT_DIR, "sscm_state.json")

# ---- Suara pejalan kaki ----
VOICE_ENABLED = True
VOICE_DIR = os.path.join(SCRIPT_DIR, "voice")              # rakaman sendiri: request.wav, wait.wav ...
VOICE_CACHE_DIR = os.path.join(SCRIPT_DIR, "voice_cache")  # WAV hasil espeak-ng (dirender sekali)
VOICE_NAME = "ms+f3"            # suara espeak-ng (varian perempuan)
VOICE_SPEED = 115
VOICE_PITCH = 50
VOICE_WORD_GAP = 6            # jeda antara perkataan (x10 ms) - lebih jelas
VOICE_AMPLITUDE = 110         # 0-200; rendah supaya tak herot pada volume Pi 100%
VOICE_NORMALIZE = True        # seragamkan kenyaringan + senyap awal (elak suku kata pertama terpotong)
VOICE_PEAK = 0.85
VOICE_CHIME = True            # bunyi 'ting-tong' perhatian sebelum mesej penting
VOICE_CHIME_KEYS = ("request", "cross", "stop", "fault")
VOICE_REPEAT = {"request": 2, "stop": 2, "fault": 2}   # ulang mesej (tempat bising)
VOICE_REPEAT_GAP = 1.0
VOICE_QUIET_HOURS = None       # contoh (22, 6) = senyap 10 malam - 6 pagi
VOICE_CROSS_REPEAT_SECONDS = 8.0   # ulang "sila melintas" semasa hijau (0 = mati)
# Input isyarat HIJAU pejalan kaki daripada PLC (melalui pengasing/optocoupler, 3.3V sahaja!)
GPIO_PED_GREEN_PIN = None      # contoh: 27  (None = tidak disambung)
PED_GREEN_ACTIVE_HIGH = True
PED_GREEN_DEBOUNCE = 0.2
VOICE_PHRASES = {
    "request": "Permohonan diterima. Sila tunggu. Isyarat pejalan kaki akan bertukar hijau.",
    "wait": "Permohonan sedang diproses. Sila tunggu.",
    "cross": "Isyarat hijau. Sila melintas dengan berhati-hati.",
    "cross_repeat": "Sila melintas dengan berhati-hati.",
    "stop": "Isyarat merah. Jangan mula melintas.",
    "fault": "Sistem tidak berfungsi. Sila berhati-hati semasa melintas.",
}
TARGET_GESTURE = "Open_Palm"
GESTURE_MIN_SCORE = 0.55
MIN_HAND_SIZE_PX = 110
EXTRA_FINGER_CHECK = 4
MP_DETECT_CONF = 0.5
MP_TRACK_CONF = 0.5
MIN_EXTENDED_FINGERS = 4

# Ketepatan jari
FINGER_STRAIGHT_ANGLE = 155
FINGER_TIP_ANGLE = 140
FINGER_REACH_RATIO = 1.10
THUMB_IP_ANGLE = 145
THUMB_MCP_ANGLE = 135
THUMB_AWAY_RATIO = 0.55
SMOOTH_FRAMES = 5

# Mask muka
FACE_MASK = True
FACE_DETECT_WIDTH = 320
FACE_DETECT_EVERY_N = 3
FACE_HOLD_CYCLES = 3
FACE_IOU_REJECT = 0.45
SHOW_FACE_BOX = True

# Fallback warna kulit
MIN_CONTOUR_AREA = 2500
MAX_CONTOUR_AREA = 70000
MIN_DEFECTS_FOR_OPEN_PALM = 3
MAX_WIDTH_RATIO = 0.60
MAX_HEIGHT_RATIO = 0.90
YCRCB_LOWER = np.array([0, 140, 85], dtype=np.uint8)
YCRCB_UPPER = np.array([255, 170, 125], dtype=np.uint8)
HSV_LOWER = np.array([0, 40, 60], dtype=np.uint8)
HSV_UPPER = np.array([20, 255, 255], dtype=np.uint8)
ROI_X1, ROI_X2 = 0.08, 0.96
ROI_Y1, ROI_Y2 = 0.08, 0.98

# Gaya lukisan kamera (BGR)
SKELETON_LINE = (0, 255, 0)
SKELETON_DOT = (0, 0, 255)
BOX_COLOUR = (255, 0, 255)
LABEL_COLOUR = (50, 255, 200)
FACE_COLOUR = (150, 150, 150)

# ---- Tema HMI (ISA-101: kelabu neutral, warna = maklumat) ----
APP_BG = "#2B2F33"
HEADER_BG = "#1E2124"
PANEL_BG = "#363B40"
TITLE_BG = "#2F3438"
LINE = "#4A5057"
VIDEO_BG = "#111315"
TEXT = "#E6E8EA"
MUTED = "#9AA3AB"
DARK = "#101214"
LAMP_OFF = "#59616A"
OK = "#3FA06B"        # normal / aktif
RED = "#E5484D"       # P1
ORANGE = "#F0883E"    # P2
YELLOW = "#E9C03A"    # P3
CYAN = "#38B6D8"      # P4 / sedang mengesan
STEEL = "#4F5D6B"     # neutral aktif (cooldown / memulakan)
IDLE_BG = "#3B4147"
BANNER_OK = "#33383D"

UI_FONT = "DejaVu Sans" if sys.platform.startswith("linux") else "Segoe UI"
MONO_FONT = "DejaVu Sans Mono" if sys.platform.startswith("linux") else "Consolas"

# keutamaan alarm: nama, warna latar, warna teks, warna latar kelip
ALARM_STYLE = {
    1: ("KRITIKAL", RED, "#FFFFFF", "#7A2427"),
    2: ("UTAMA", ORANGE, DARK, "#8A4E22"),
    3: ("KECIL", YELLOW, DARK, YELLOW),
    4: ("MAKLUMAT", CYAN, DARK, CYAN),
}

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]

# ------------------------------------------------------------
# 2. HARDWARE (GPIO), LOG KEKAL & UTILITI SISTEM
# ------------------------------------------------------------
GPIO = None
GPIO_BACKEND = "-"
_LOCK_FH = None
_FILE_LOG = logging.getLogger("sscm")


def setup_file_log():
    _FILE_LOG.setLevel(logging.INFO)
    try:
        h = RotatingFileHandler(LOG_FILE, maxBytes=300_000, backupCount=3, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
        _FILE_LOG.addHandler(h)
    except Exception as exc:
        print("Log fail tidak dapat dibuka:", exc)


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    today = date.today().isoformat()
    if d.get("date") != today:
        d["date"] = today
        d["today"] = 0
    d.setdefault("today", 0)
    d.setdefault("total", 0)
    d.setdefault("last", "-")
    return d


def save_state(d):
    try:
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(tmp, STATE_FILE)
    except Exception as exc:
        print("Simpan state gagal:", exc)


class PinctrlGPIO:
    """Pengganti ringkas RPi.GPIO guna arahan 'pinctrl' (ada pada Raspberry Pi OS Bookworm/Trixie).
    Digunakan jika modul RPi.GPIO tiada (cth. Python 3.12 dalam venv uv)."""
    BCM, OUT, IN, LOW, HIGH = "BCM", "out", "in", 0, 1
    PUD_UP, PUD_DOWN, PUD_OFF = "pu", "pd", "pn"

    def setwarnings(self, _flag):
        pass

    def setmode(self, _mode):
        pass

    def _run(self, *args):
        r = subprocess.run(["pinctrl", *[str(a) for a in args]],
                           capture_output=True, text=True, timeout=3)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout or "pinctrl gagal").strip())
        return r.stdout

    def setup(self, pin, mode, initial=None, pull_up_down=None):
        if mode == self.OUT:
            self._run("set", pin, "op", "dh" if initial == self.HIGH else "dl")
        else:
            self._run("set", pin, "ip", pull_up_down or self.PUD_OFF)

    def output(self, pin, value):
        self._run("set", pin, "op", "dh" if value else "dl")

    def input(self, pin):
        m = re.search(r"\|\s*(hi|lo)\b", self._run("get", pin))
        if not m:
            raise RuntimeError("pinctrl get: format tidak dikenali")
        return 1 if m.group(1) == "hi" else 0

    def cleanup(self):
        pass


def init_gpio():
    global GPIO, GPIO_BACKEND
    if not USE_GPIO:
        return
    backend, name = None, "RPi.GPIO"
    try:
        import RPi.GPIO as _G
        backend = _G
    except Exception:
        if shutil.which("pinctrl"):
            backend, name = PinctrlGPIO(), "pinctrl"
    if backend is None:
        raise RuntimeError("GPIO tiada: pasang RPi.GPIO atau pastikan arahan 'pinctrl' ada. "
                           "Untuk ujian komputer riba, tukar USE_GPIO=False.")
    try:
        backend.setwarnings(False)
        backend.setmode(backend.BCM)
        backend.setup(GPIO_PIN, backend.OUT, initial=backend.LOW)
        backend.output(GPIO_PIN, backend.LOW)
        if GPIO_PED_GREEN_PIN is not None:
            backend.setup(GPIO_PED_GREEN_PIN, backend.IN,
                          pull_up_down=backend.PUD_DOWN if PED_GREEN_ACTIVE_HIGH else backend.PUD_UP)
        GPIO = backend
        GPIO_BACKEND = name
    except Exception as exc:
        raise RuntimeError(f"GPIO gagal dimulakan ({name}). Semak kebenaran (kumpulan gpio). "
                           "Untuk ujian komputer riba, tukar USE_GPIO=False.") from exc


def gpio_low():
    if GPIO is not None:
        try:
            GPIO.output(GPIO_PIN, GPIO.LOW)
        except Exception:
            pass


def gpio_high():
    if GPIO is not None:
        GPIO.output(GPIO_PIN, GPIO.HIGH)


atexit.register(gpio_low)


def ensure_single_instance():
    global _LOCK_FH
    if not HAS_FCNTL:
        return
    try:
        _LOCK_FH = open("/tmp/sscm.lock", "w")
        fcntl.flock(_LOCK_FH, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("SSCM sudah berjalan; keluar.")
        sys.exit(0)


def read_cpu_temp():
    try:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            return int(f.read().strip()) / 1000.0
    except Exception:
        return None


def read_ped_green():
    """Isyarat hijau pejalan kaki daripada PLC (input GPIO). None = tidak dikonfigurasi."""
    if GPIO is None or GPIO_PED_GREEN_PIN is None:
        return None
    try:
        v = bool(GPIO.input(GPIO_PED_GREEN_PIN))
        return v if PED_GREEN_ACTIVE_HIGH else (not v)
    except Exception:
        return None


_ANY_PLAYERS = (
    ("mpg123", ["mpg123", "-q"]),
    ("ffplay", ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]),
    ("cvlc", ["cvlc", "--play-and-exit", "-q"]),
    ("mplayer", ["mplayer", "-really-quiet"]),
    ("paplay", ["paplay"]),
)


class VoiceAnnouncer:
    """Suara tanpa menyekat UI.
    Keutamaan sumber: rakaman dalam voice/ (wav/mp3/ogg, cth. dari make_voice.py)
    -> WAV espeak-ng (dinormalkan, cache) -> espeak-ng terus.
    Mesej keselamatan (interrupt=True) memotong mesej lain."""

    def __init__(self):
        self.enabled = bool(VOICE_ENABLED)
        self.ready = not self.enabled
        self.available = False
        self.summary = "" if self.enabled else "Suara dimatikan (VOICE_ENABLED=False)"
        self.files = {}
        self.chime = None
        self.tts = None
        self.player = None        # pemain WAV: aplay / paplay / winsound
        self.any_player = None    # pemain MP3/OGG
        self._q = deque()
        self._cv = threading.Condition()
        self._plock = threading.Lock()
        self._proc = None
        self._last = {}
        self._gen = 0
        self._stop = False
        if self.enabled:
            threading.Thread(target=self._run, daemon=True).start()

    @staticmethod
    def _quiet():
        if not VOICE_QUIET_HOURS:
            return False
        s, e = VOICE_QUIET_HOURS
        h = datetime.now().hour
        return (s <= h < e) if s < e else (h >= s or h < e)

    def _tts_args(self, text, out=None):
        a = [self.tts, "-v", VOICE_NAME, "-s", str(VOICE_SPEED), "-p", str(VOICE_PITCH),
             "-a", str(VOICE_AMPLITUDE), "-g", str(VOICE_WORD_GAP)]
        if out:
            a += ["-w", out]
        return a + [text]

    def _cmd_for(self, path):
        ext = os.path.splitext(path)[1].lower()
        if ext == ".wav" and self.player == "aplay":
            return ["aplay", "-q", path]
        if ext == ".wav" and self.player == "paplay":
            return ["paplay", path]
        if self.any_player:
            return self.any_player + [path]
        return None

    def _can_play(self, path):
        if self.player == "winsound":
            return path.lower().endswith(".wav")
        return self._cmd_for(path) is not None

    @staticmethod
    def _post_process_wav(path):
        """Seragamkan puncak bunyi, fade 10 ms, tambah senyap awal/akhir (elak herotan & potongan)."""
        import wave
        with wave.open(path, "rb") as w:
            params = w.getparams()
            raw = w.readframes(w.getnframes())
        if params.sampwidth != 2:
            return
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
        if x.size < 16:
            return
        peak = float(np.max(np.abs(x))) or 1.0
        x *= (VOICE_PEAK * 32767.0) / peak
        ch, fr = params.nchannels, params.framerate
        f = min(max(1, int(fr * 0.01)) * ch, x.size // 2)
        ramp = np.linspace(0.0, 1.0, f, dtype=np.float32)
        x[:f] *= ramp
        x[-f:] *= ramp[::-1]
        head = np.zeros(int(fr * 0.25) * ch, dtype=np.float32)
        tail = np.zeros(int(fr * 0.15) * ch, dtype=np.float32)
        y = np.concatenate([head, x, tail]).astype(np.int16)
        tmp = path + ".tmp"
        with wave.open(tmp, "wb") as w:
            w.setnchannels(ch)
            w.setsampwidth(2)
            w.setframerate(fr)
            w.writeframes(y.tobytes())
        os.replace(tmp, path)

    @staticmethod
    def _make_chime(path):
        """Bunyi 'ting-tong' dua nada (E5 -> C5) untuk menarik perhatian."""
        import wave
        sr = 44100

        def note(freq, dur):
            tt = np.arange(int(sr * dur)) / float(sr)
            env = np.exp(-4.0 * tt / dur) * (1.0 - np.exp(-tt * 400.0))
            return env * (np.sin(2 * np.pi * freq * tt) + 0.3 * np.sin(4 * np.pi * freq * tt))

        y = np.concatenate([np.zeros(int(sr * 0.25)), note(659.25, 0.28),
                            note(523.25, 0.45), np.zeros(int(sr * 0.2))])
        y = y / (np.max(np.abs(y)) or 1.0) * 0.8
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes((y * 32767).astype(np.int16).tobytes())

    def _prepare(self):
        for d in (VOICE_DIR, VOICE_CACHE_DIR):
            try:
                os.makedirs(d, exist_ok=True)
            except Exception:
                pass
        self.tts = shutil.which("espeak-ng") or shutil.which("espeak")
        if os.name == "nt":
            try:
                import winsound  # noqa: F401
                self.player = "winsound"
            except Exception:
                self.player = None
        else:
            for p in ("aplay", "paplay"):
                if shutil.which(p):
                    self.player = p
                    break
            for name, cmd in _ANY_PLAYERS:
                if shutil.which(name):
                    self.any_player = cmd
                    break
        custom_n = tts_n = 0
        for key, text in VOICE_PHRASES.items():
            custom = next((os.path.join(VOICE_DIR, key + e) for e in (".wav", ".mp3", ".ogg")
                           if os.path.isfile(os.path.join(VOICE_DIR, key + e))), None)
            if custom and self._can_play(custom):
                self.files[key] = custom
                custom_n += 1
                continue
            if self.tts and self.player:
                tag = hashlib.md5(
                    f"{text}|{VOICE_NAME}|{VOICE_SPEED}|{VOICE_PITCH}|{VOICE_AMPLITUDE}|"
                    f"{VOICE_WORD_GAP}|{VOICE_NORMALIZE}|{VOICE_PEAK}|v2".encode()).hexdigest()[:8]
                path = os.path.join(VOICE_CACHE_DIR, f"{key}_{tag}.wav")
                if not os.path.isfile(path):
                    try:
                        subprocess.run(self._tts_args(text, path), stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, timeout=20)
                        if VOICE_NORMALIZE and os.path.isfile(path):
                            self._post_process_wav(path)
                    except Exception:
                        pass
                if os.path.isfile(path) and os.path.getsize(path) > 100:
                    self.files[key] = path
                    tts_n += 1
        if VOICE_CHIME and self.player:
            cpath = os.path.join(VOICE_CACHE_DIR, "chime.wav")
            try:
                if not os.path.isfile(cpath):
                    self._make_chime(cpath)
                if self._can_play(cpath):
                    self.chime = cpath
            except Exception:
                self.chime = None
        self.available = bool(self.tts) or any(self._can_play(p) for p in self.files.values())
        self.summary = (f"Suara: {custom_n} rakaman sendiri, {tts_n} espeak-ng, "
                        f"chime={'ya' if self.chime else 'tiada'}, "
                        f"pemain={self.player or self.any_player and self.any_player[0] or 'tiada'}")
        if custom_n == 0:
            self.summary += " | Tip: jalankan make_voice.py untuk suara lebih jelas"

    def _kill(self):
        if self.player == "winsound":
            try:
                import winsound
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass
        with self._plock:
            p = self._proc
        if p is not None and p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass

    def _run_cmd(self, cmd):
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with self._plock:
            self._proc = proc
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
        with self._plock:
            if self._proc is proc:
                self._proc = None

    def _play_path(self, path):
        try:
            if self.player == "winsound" and path.lower().endswith(".wav"):
                import winsound
                winsound.PlaySound(path, winsound.SND_FILENAME)
                return
            cmd = self._cmd_for(path)
            if cmd:
                self._run_cmd(cmd)
        except Exception as exc:
            print("Ralat suara:", exc, flush=True)

    def _play_key(self, key):
        path = self.files.get(key)
        try:
            if path and self._can_play(path):
                self._play_path(path)
            elif self.tts:
                self._run_cmd(self._tts_args(VOICE_PHRASES[key]))
        except Exception as exc:
            print("Ralat suara:", exc, flush=True)

    def _play(self, key):
        gen = self._gen
        if VOICE_CHIME and key in VOICE_CHIME_KEYS and self.chime:
            self._play_path(self.chime)
        times = max(1, int(VOICE_REPEAT.get(key, 1)))
        for i in range(times):
            if gen != self._gen or self._stop:
                return
            self._play_key(key)
            if i + 1 < times:
                t_end = time.monotonic() + VOICE_REPEAT_GAP
                while time.monotonic() < t_end:
                    if gen != self._gen or self._stop:
                        return
                    time.sleep(0.05)

    def _run(self):
        try:
            self._prepare()
        except Exception as exc:
            self.available = False
            self.summary = f"Suara gagal disediakan: {exc}"
        self.ready = True
        while True:
            with self._cv:
                while not self._q and not self._stop:
                    self._cv.wait(0.5)
                if self._stop:
                    return
                key, t, max_age = self._q.popleft()
            if time.monotonic() - t > max_age:
                continue
            if self.available:
                self._play(key)

    def say(self, key, interrupt=False, min_interval=0.0, max_age=4.0):
        if not self.enabled or key not in VOICE_PHRASES or self._quiet():
            return False
        now = time.monotonic()
        if now - self._last.get(key, -1e9) < min_interval:
            return False
        self._last[key] = now
        with self._cv:
            if interrupt:
                self._q.clear()
                self._gen += 1
                self._kill()
            self._q.append((key, now, max_age))
            while len(self._q) > 3:
                self._q.popleft()
            self._cv.notify()
        return True

    def stop(self):
        with self._cv:
            self._stop = True
            self._gen += 1
            self._cv.notify_all()
        self._kill()


# ------------------------------------------------------------
# 3. KAMERA (THREAD BERASINGAN)
# ------------------------------------------------------------
class CameraReader:
    def __init__(self, cap):
        self.cap = cap
        self.lock = threading.Lock()
        self.frame = None
        self.seq = 0
        self.last_ok_time = time.monotonic()
        self.stop_flag = False
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _loop(self):
        while not self.stop_flag:
            try:
                ok, frame = self.cap.read()
            except Exception:
                ok, frame = False, None
            if ok and frame is not None:
                with self.lock:
                    self.frame = frame
                    self.seq += 1
                    self.last_ok_time = time.monotonic()
            else:
                time.sleep(0.05)

    def get(self):
        with self.lock:
            frame = None if self.frame is None else self.frame.copy()
            seq = self.seq
            age = time.monotonic() - self.last_ok_time
        return frame, seq, age

    def stop(self):
        self.stop_flag = True
        self.thread.join(timeout=1.5)
        try:
            self.cap.release()
        except Exception:
            pass


def open_camera():
    if os.name == 'nt':
        cap = cv2.VideoCapture(CAMERA_INDEX)
    else:
        cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_V4L2)
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(CAMERA_INDEX)

    if not cap.isOpened():
        cap.release()
        raise RuntimeError("Kamera USB tidak dijumpai")

    try:
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    except Exception:
        pass
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
    cap.set(cv2.CAP_PROP_FPS, CAMERA_FPS)
    try:
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    except Exception:
        pass
    return cap


# ------------------------------------------------------------
# 4. PENGESAN TANGAN
# ------------------------------------------------------------
def empty_result():
    return {"hands": [], "total": 0, "valid": False, "label": None, "score": 0.0}


def _angle(a, b, c):
    ba, bc = a - b, c - b
    na, nc = np.linalg.norm(ba), np.linalg.norm(bc)
    if na < 1e-6 or nc < 1e-6:
        return 0.0
    return float(np.degrees(np.arccos(np.clip(np.dot(ba, bc) / (na * nc), -1.0, 1.0))))


FINGER_JOINTS = {
    "Telunjuk": (5, 6, 7, 8),
    "Tengah": (9, 10, 11, 12),
    "Manis": (13, 14, 15, 16),
    "Kelingking": (17, 18, 19, 20),
}


def analyze_landmarks(pts3):
    wrist = pts3[0]
    palm = max(float(np.linalg.norm(pts3[9] - wrist)), 1.0)
    flags = {}
    for name, (mcp, pip, dip, tip) in FINGER_JOINTS.items():
        a_pip = _angle(pts3[mcp], pts3[pip], pts3[dip])
        a_dip = _angle(pts3[pip], pts3[dip], pts3[tip])
        reach = (np.linalg.norm(pts3[tip] - wrist) >
                 np.linalg.norm(pts3[pip] - wrist) * FINGER_REACH_RATIO)
        flags[name] = bool(a_pip > FINGER_STRAIGHT_ANGLE and a_dip > FINGER_TIP_ANGLE and reach)

    ang_ip = _angle(pts3[2], pts3[3], pts3[4])
    ang_mcp = _angle(pts3[1], pts3[2], pts3[3])
    away = np.linalg.norm(pts3[4] - pts3[5]) > THUMB_AWAY_RATIO * palm
    farther = np.linalg.norm(pts3[4] - pts3[17]) > np.linalg.norm(pts3[3] - pts3[17])
    flags["Ibu jari"] = bool(ang_ip > THUMB_IP_ANGLE and ang_mcp > THUMB_MCP_ANGLE
                             and away and farther)

    size = float(np.linalg.norm(pts3[12][:2] - wrist[:2]))
    return flags, sum(flags.values()), size


def _inside(norm_landmarks, margin=0.02):
    return all(-margin <= p.x <= 1 + margin and -margin <= p.y <= 1 + margin
               for p in norm_landmarks)


class CountSmoother:
    def __init__(self, n):
        self.buf = deque(maxlen=max(1, n))

    def clear(self):
        self.buf.clear()

    def push(self, v):
        self.buf.append(v)
        c = Counter(self.buf)
        top = max(c.values())
        for x in reversed(self.buf):
            if c[x] == top:
                return x
        return v


class FaceMasker:
    def __init__(self):
        self.cascade = None
        paths = []
        try:
            paths.append(cv2.data.haarcascades)
        except Exception:
            pass
        paths += ["/usr/share/opencv4/haarcascades/", "/usr/share/opencv/haarcascades/"]
        for base in paths:
            try:
                c = cv2.CascadeClassifier(base + "haarcascade_frontalface_default.xml")
                if not c.empty():
                    self.cascade = c
                    break
            except Exception:
                continue
        self.enabled = bool(FACE_MASK and self.cascade is not None)
        self.faces = []
        self.miss = 0
        self.cycle = 0

    def update(self, frame):
        if not self.enabled:
            return
        self.cycle += 1
        if self.cycle % FACE_DETECT_EVERY_N:
            return
        h, w = frame.shape[:2]
        s = FACE_DETECT_WIDTH / float(w)
        small = cv2.resize(frame, (FACE_DETECT_WIDTH, max(1, int(h * s))),
                           interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        found = self.cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=6,
                                              minSize=(24, 24))
        arr = np.array(found).reshape(-1, 4)
        if len(arr) > 0:
            self.faces = [(int(x / s), int(y / s), int(fw / s), int(fh / s))
                          for x, y, fw, fh in arr]
            self.miss = 0
        else:
            self.miss += 1
            if self.miss > FACE_HOLD_CYCLES:
                self.faces = []

    def is_face(self, bbox):
        if not self.faces:
            return False
        x1, y1, x2, y2 = bbox
        ha = max(1, (x2 - x1) * (y2 - y1))
        for (fx, fy, fw, fh) in self.faces:
            ix = max(0, min(x2, fx + fw) - max(x1, fx))
            iy = max(0, min(y2, fy + fh) - max(y1, fy))
            inter = ix * iy
            union = ha + fw * fh - inter
            if union > 0 and inter / union >= FACE_IOU_REJECT:
                return True
        return False

    def blank(self, mask):
        cleaned = mask.copy()
        H, W = cleaned.shape
        for (x, y, w, h) in self.faces:
            cleaned[max(0, y - int(h * 0.30)):min(H, y + h + int(h * 0.70)),
                    max(0, x - int(w * 0.25)):min(W, x + w + int(w * 0.25))] = 0
        return cleaned

    def draw(self, frame):
        if not (SHOW_FACE_BOX and self.enabled):
            return
        for (x, y, w, h) in list(self.faces):
            cv2.rectangle(frame, (x, y), (x + w, y + h), FACE_COLOUR, 1)
            cv2.putText(frame, "MUKA (diabaikan)", (x, max(14, y - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, FACE_COLOUR, 1, cv2.LINE_AA)


def make_hand(pts, side, label, score, valid, flags, count, w, h):
    x1, y1 = pts.min(axis=0)
    x2, y2 = pts.max(axis=0)
    pad = 14
    bbox = (int(max(0, x1 - pad)), int(max(0, y1 - pad)),
            int(min(w - 1, x2 + pad)), int(min(h - 1, y2 + pad)))
    return {"side": side, "points": pts, "label": label, "score": score,
            "valid": valid, "flags": flags, "count": count, "bbox": bbox,
            "contour": None}


def finish_result(hands):
    res = empty_result()
    res["hands"] = hands
    res["total"] = sum(h["count"] for h in hands)
    best = next((h for h in hands if h["valid"]), hands[0] if hands else None)
    if best is not None:
        res["valid"] = any(h["valid"] for h in hands)
        res["label"] = best["label"]
        res["score"] = best["score"]
    return res


def draw_hands(frame, res):
    H = frame.shape[0]
    for hd in res["hands"]:
        pts = hd["points"]
        if pts is None:
            continue
        for a, b in HAND_CONNECTIONS:
            cv2.line(frame, (int(pts[a][0]), int(pts[a][1])),
                     (int(pts[b][0]), int(pts[b][1])), SKELETON_LINE, 2, cv2.LINE_AA)
        for p in pts:
            cv2.circle(frame, (int(p[0]), int(p[1])), 4, SKELETON_DOT, -1, cv2.LINE_AA)
        x1, y1, x2, y2 = hd["bbox"]
        cv2.rectangle(frame, (x1, y1), (x2, y2), BOX_COLOUR, 2)
        cv2.putText(frame, hd["side"], (x1, max(18, y1 - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, BOX_COLOUR, 2, cv2.LINE_AA)
        if hd["label"]:
            cv2.putText(frame, f"{hd['label']} ({hd['score']:.2f})",
                        (x1, min(H - 6, y2 + 20)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, LABEL_COLOUR, 2, cv2.LINE_AA)


def _small_rgb(frame):
    h, w = frame.shape[:2]
    if w > DETECT_WIDTH:
        dh = max(1, int(h * DETECT_WIDTH / float(w)))
        frame = cv2.resize(frame, (DETECT_WIDTH, dh), interpolation=cv2.INTER_AREA)
    return np.ascontiguousarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))


class GestureRecognizerDetector:
    name = "GESTURE REC"

    def __init__(self, masker):
        if not HAS_TASKS:
            raise RuntimeError("mediapipe.tasks tidak tersedia")
        if not os.path.isfile(MODEL_PATH):
            raise FileNotFoundError(f"Model tiada: {MODEL_PATH}")
        self.masker = masker
        opts = mp_vision.GestureRecognizerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
            running_mode=mp_vision.RunningMode.VIDEO,
            num_hands=NUM_HANDS,
            min_hand_detection_confidence=MP_DETECT_CONF,
            min_hand_presence_confidence=MP_DETECT_CONF,
            min_tracking_confidence=MP_TRACK_CONF,
        )
        self.rec = mp_vision.GestureRecognizer.create_from_options(opts)
        self.last_ts = 0

    def close(self):
        try:
            self.rec.close()
        except Exception:
            pass

    def detect(self, frame):
        h, w = frame.shape[:2]
        self.masker.update(frame)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=_small_rgb(frame))
        ts = max(int(time.monotonic() * 1000), self.last_ts + 1)
        self.last_ts = ts
        out = self.rec.recognize_for_video(mp_img, ts)

        hands = []
        for i, lms in enumerate(out.hand_landmarks or []):
            pts3 = np.array([[p.x * w, p.y * h, p.z * w] for p in lms], dtype=np.float32)
            pts = pts3[:, :2]
            side = "?"
            if out.handedness and i < len(out.handedness) and out.handedness[i]:
                side = out.handedness[i][0].category_name
            label, score = None, 0.0
            if out.gestures and i < len(out.gestures) and out.gestures[i]:
                top = out.gestures[i][0]
                label, score = top.category_name, float(top.score)
            flags, count, size = analyze_landmarks(pts3)
            ok = (label == TARGET_GESTURE and score >= GESTURE_MIN_SCORE
                  and size >= MIN_HAND_SIZE_PX and _inside(lms))
            if ok and EXTRA_FINGER_CHECK and count < EXTRA_FINGER_CHECK:
                ok = False
            hd = make_hand(pts, side, label, score, bool(ok), flags, count, w, h)
            if self.masker.is_face(hd["bbox"]):
                continue
            hands.append(hd)
        return finish_result(hands)

    def draw(self, frame, res):
        draw_hands(frame, res)


class MediaPipeHandDetector:
    name = "HANDS (JARI)"

    def __init__(self, masker):
        if not HAS_SOLUTIONS:
            raise RuntimeError("mediapipe.solutions tidak tersedia")
        self.masker = masker
        self.hands = mp.solutions.hands.Hands(
            static_image_mode=False, max_num_hands=NUM_HANDS, model_complexity=0,
            min_detection_confidence=0.6, min_tracking_confidence=0.5)

    def close(self):
        try:
            self.hands.close()
        except Exception:
            pass

    def detect(self, frame):
        h, w = frame.shape[:2]
        self.masker.update(frame)
        rgb = _small_rgb(frame)
        rgb.flags.writeable = False
        out = self.hands.process(rgb)
        hands = []
        for i, hl in enumerate(out.multi_hand_landmarks or []):
            lms = hl.landmark
            pts3 = np.array([[p.x * w, p.y * h, p.z * w] for p in lms], dtype=np.float32)
            pts = pts3[:, :2]
            side = "?"
            if out.multi_handedness and i < len(out.multi_handedness):
                side = out.multi_handedness[i].classification[0].label
            flags, count, size = analyze_landmarks(pts3)
            palm = count >= MIN_EXTENDED_FINGERS and size >= MIN_HAND_SIZE_PX and _inside(lms)
            hd = make_hand(pts, side, TARGET_GESTURE if palm else f"{count} jari",
                           count / 5.0, bool(palm), flags, count, w, h)
            if self.masker.is_face(hd["bbox"]):
                continue
            hands.append(hd)
        return finish_result(hands)

    def draw(self, frame, res):
        draw_hands(frame, res)


def make_skin_mask(frame):
    ycrcb = cv2.cvtColor(frame, cv2.COLOR_BGR2YCrCb)
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.bitwise_and(cv2.inRange(ycrcb, YCRCB_LOWER, YCRCB_UPPER),
                           cv2.inRange(hsv, HSV_LOWER, HSV_UPPER))
    h, w = mask.shape
    roi = np.zeros_like(mask)
    roi[int(h * ROI_Y1):int(h * ROI_Y2), int(w * ROI_X1):int(w * ROI_X2)] = 255
    mask = cv2.bitwise_and(mask, roi)
    kernel = np.ones((5, 5), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    mask = cv2.GaussianBlur(mask, (5, 5), 0)
    _, mask = cv2.threshold(mask, 80, 255, cv2.THRESH_BINARY)
    return mask


def count_fingers_by_defects(contour):
    hull_indices = cv2.convexHull(contour, returnPoints=False)
    if hull_indices is None or len(hull_indices) < 4:
        return 0
    try:
        defects = cv2.convexityDefects(contour, hull_indices)
    except cv2.error:
        return 0
    if defects is None:
        return 0
    count = 0
    area = max(cv2.contourArea(contour), 1.0)
    for i in range(defects.shape[0]):
        s, e, f, d = [int(v) for v in defects[i].reshape(-1)[:4]]
        start = contour[s].reshape(-1)[:2].astype(np.float32)
        end = contour[e].reshape(-1)[:2].astype(np.float32)
        far = contour[f].reshape(-1)[:2].astype(np.float32)
        if d / 256.0 > max(12.0, 0.025 * np.sqrt(area)) and _angle(start, far, end) < 95:
            count += 1
    return count


def is_plausible_hand(contour, fw, fh):
    x, y, w, h = cv2.boundingRect(contour)
    if w > fw * MAX_WIDTH_RATIO or h > fh * MAX_HEIGHT_RATIO:
        return False
    rx1, rx2 = int(fw * ROI_X1), int(fw * ROI_X2)
    ry1 = int(fh * ROI_Y1)
    m = 3
    return not (x <= rx1 + m or x + w >= rx2 - m or y <= ry1 + m)


class ColorHandDetector:
    name = "WARNA KULIT"

    def __init__(self, masker):
        self.masker = masker
        self.last_contour = None
        self.last_valid = False

    def close(self):
        pass

    def detect(self, frame):
        self.last_contour = None
        self.last_valid = False
        self.masker.update(frame)
        mask = self.masker.blank(make_skin_mask(frame))
        fh, fw = mask.shape
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cands = [c for c in contours
                 if MIN_CONTOUR_AREA <= cv2.contourArea(c) <= MAX_CONTOUR_AREA
                 and is_plausible_hand(c, fw, fh)]
        if not cands:
            return empty_result()
        contour = max(cands, key=cv2.contourArea)
        self.last_contour = contour
        area = cv2.contourArea(contour)
        solidity = area / max(cv2.contourArea(cv2.convexHull(contour)), 1.0)
        x, y, w, h = cv2.boundingRect(contour)
        res = empty_result()
        if solidity < 0.35 or solidity > 0.98 or w < 35 or h < 45 or h / max(w, 1) < 0.65:
            return res
        gaps = count_fingers_by_defects(contour)
        valid = gaps >= MIN_DEFECTS_FOR_OPEN_PALM
        self.last_valid = valid
        fingers = min(5, gaps + 1) if gaps > 0 else 0
        hd = {"side": "?", "points": None, "label": TARGET_GESTURE if valid else None,
              "score": min(1.0, gaps / 4.0), "valid": valid, "flags": None,
              "count": fingers, "bbox": (x, y, x + w, y + h), "contour": contour}
        return finish_result([hd])

    def draw(self, frame, res):
        if self.last_contour is not None:
            cv2.drawContours(frame, [self.last_contour], -1,
                             (0, 255, 0) if self.last_valid else (0, 165, 255), 2)


def download_model(log):
    try:
        log("Memuat turun model gesture_recognizer.task (~8 MB)...")
        tmp = MODEL_PATH + ".part"
        urllib.request.urlretrieve(MODEL_URL, tmp)
        os.replace(tmp, MODEL_PATH)
        log("Model berjaya dimuat turun.")
        return True
    except Exception as exc:
        log(f"Muat turun model gagal: {exc}")
        return False


def mediapipe_native_ok(log=print):
    """Ujian muat pustaka natif MediaPipe (proses berasingan) - SIGILL tak boleh ditangkap."""
    global MP_NOTE
    size = os.path.getsize(MODEL_PATH) if os.path.isfile(MODEL_PATH) else 0
    ok, note = probe_mediapipe(_PROBE_NATIVE, [MODEL_PATH] if size else [], f"native-{size}")
    if not ok:
        MP_NOTE = note
        log(note)
    return ok


def create_detector(log=print):
    masker = FaceMasker()
    log("Mask muka: " + ("AKTIF" if masker.enabled else "MATI (cascade tiada / FACE_MASK=False)"))
    if HAS_MEDIAPIPE and (HAS_TASKS or HAS_SOLUTIONS):
        if HAS_TASKS and not os.path.isfile(MODEL_PATH):
            download_model(log)
        if not mediapipe_native_ok(log):
            log("MediaPipe tidak boleh digunakan pada sistem ini -> mod fallback warna kulit.")
            return ColorHandDetector(masker)
    if HAS_TASKS:
        if not os.path.isfile(MODEL_PATH):
            download_model(log)
        if os.path.isfile(MODEL_PATH):
            try:
                return GestureRecognizerDetector(masker)
            except Exception as exc:
                log(f"Gesture Recognizer gagal: {exc}")
        else:
            log("Model tiada; letak gesture_recognizer.task sebelah fail ini.")
    elif not HAS_MEDIAPIPE:
        log(MP_NOTE or "MediaPipe tidak dipasang (pip install \"mediapipe==0.10.18\").")
    if HAS_SOLUTIONS:
        try:
            return MediaPipeHandDetector(masker)
        except Exception as exc:
            log(f"MediaPipe Hands gagal: {exc}")
    log("Guna kaedah warna kulit (kurang tepat).")
    return ColorHandDetector(masker)


class DetectionWorker:
    def __init__(self, detector):
        self.detector = detector
        self.cond = threading.Condition()
        self.smoother = CountSmoother(SMOOTH_FRAMES)
        self.fps_limit = DETECT_MAX_FPS
        self.error = ""
        self.detect_ms = 0.0
        self._frame = None
        self._busy = False
        self._last_start = 0.0
        self._result = None
        self._rseq = 0
        self._rtime = None
        self.stop_flag = False
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def wants_frame(self):
        with self.cond:
            return (self._frame is None and not self._busy and
                    time.monotonic() - self._last_start >= 1.0 / max(1, self.fps_limit))

    def submit(self, frame):
        with self.cond:
            self._frame = frame
            self.cond.notify()

    def latest(self):
        with self.cond:
            return self._result, self._rseq, self._rtime

    def _loop(self):
        while True:
            with self.cond:
                while self._frame is None and not self.stop_flag:
                    self.cond.wait(0.5)
                if self.stop_flag:
                    return
                frame = self._frame
                self._frame = None
                self._busy = True
                self._last_start = time.monotonic()
            t0 = time.perf_counter()
            res, err = None, ""
            try:
                res = self.detector.detect(frame)
                if res["hands"]:
                    res["total"] = self.smoother.push(res["total"])
                else:
                    self.smoother.clear()
            except Exception as exc:
                res = None
                err = f"{type(exc).__name__}: {exc}"
                traceback.print_exc()
            ms = (time.perf_counter() - t0) * 1000.0
            with self.cond:
                self._busy = False
                self.detect_ms = ms
                self.error = err
                if res is not None:
                    self._result = res
                    self._rseq += 1
                    self._rtime = time.monotonic()

    def stop(self):
        with self.cond:
            self.stop_flag = True
            self.cond.notify_all()
        self.thread.join(timeout=3.0)


def draw_overlay(frame, total, gpio_state):
    text = f"Fingers Up: {total}"
    font = cv2.FONT_HERSHEY_SIMPLEX
    (tw, th), _ = cv2.getTextSize(text, font, 0.8, 2)
    cv2.rectangle(frame, (8, 8), (8 + tw + 16, 8 + th + 18), (0, 255, 0), -1)
    cv2.putText(frame, text, (16, 8 + th + 8), font, 0.8, (0, 0, 0), 2, cv2.LINE_AA)
    cv2.putText(frame, f"GPIO17: {gpio_state}", (10, frame.shape[0] - 12),
                font, 0.5, (235, 235, 235), 1, cv2.LINE_AA)


# ------------------------------------------------------------
# 5. PENGURUSAN ALARM (gaya ISA-18.2)
# ------------------------------------------------------------
class AlarmManager:
    """Alarm aktif -> ALM dilog; kembali normal -> RTN dilog. Auto-clear, tiada ack manual."""

    def __init__(self, on_event):
        self.active = {}
        self.on_event = on_event

    def raise_alarm(self, aid, text, prio):
        cur = self.active.get(aid)
        if cur is not None and cur["prio"] == prio and cur["text"] == text:
            return
        since = cur["since"] if cur else time.time()
        self.active[aid] = {"text": text, "prio": prio, "since": since}
        self.on_event("ALM", f"P{prio} {text}", prio)

    def clear(self, aid):
        a = self.active.pop(aid, None)
        if a is not None:
            self.on_event("RTN", f"{a['text']} - kembali normal", 0)

    def is_active(self, aid):
        return aid in self.active

    def top(self):
        if not self.active:
            return None
        return min(self.active.values(), key=lambda a: (a["prio"], a["since"]))

    def count(self):
        return len(self.active)


# ------------------------------------------------------------
# 6. WIDGET KECIL
# ------------------------------------------------------------
class Lamp:
    def __init__(self, parent, size, bg):
        self.c = tk.Canvas(parent, width=size, height=size, bg=bg, highlightthickness=0)
        self.r = self.c.create_rectangle(1, 1, size - 1, size - 1, fill=LAMP_OFF, outline=LINE)
        self._col = None

    def set(self, colour):
        if colour != self._col:
            self._col = colour
            self.c.itemconfigure(self.r, fill=colour)


class Bar:
    def __init__(self, parent, height, bg):
        self.h = height
        self.c = tk.Canvas(parent, height=height, bg=bg, highlightthickness=0)
        self.rect = self.c.create_rectangle(0, 0, 0, height, fill=CYAN, width=0)
        self.frac = 0.0
        self.colour = CYAN
        self.c.bind("<Configure>", lambda _e: self._redraw())

    def _redraw(self):
        w = self.c.winfo_width()
        self.c.coords(self.rect, 0, 0, w * self.frac, self.h)

    def set(self, frac, colour=None):
        frac = max(0.0, min(1.0, frac))
        changed = False
        if abs(frac - self.frac) > 0.004:
            self.frac = frac
            changed = True
        if colour and colour != self.colour:
            self.colour = colour
            self.c.itemconfigure(self.rect, fill=colour)
        if changed:
            self._redraw()


STATE_STYLE = {
    "idle": (IDLE_BG, TEXT, CYAN),
    "detect": (CYAN, DARK, DARK),
    "sent": (OK, DARK, DARK),
    "cool": (STEEL, TEXT, CYAN),
    "start": (STEEL, TEXT, CYAN),
    "fault": (RED, "#FFFFFF", "#FFFFFF"),
}


# ------------------------------------------------------------
# 7. HMI UTAMA (TANPA BUTANG)
# ------------------------------------------------------------
class SSCMApp:
    def __init__(self, root):
        self.root = root
        self.root.title("SSCM | Smart School Crossing Management")
        self.root.configure(bg=APP_BG)
        self.root.geometry("1280x720")
        self.root.minsize(800, 480)
        self.fullscreen = FULLSCREEN
        if FULLSCREEN:
            self.root.attributes("-fullscreen", True)
        self.root.update_idletasks()
        ref_h = self.root.winfo_screenheight() if FULLSCREEN else 720
        self.scale = max(0.75, min(1.5, ref_h / 800.0))
        self.root.bind("<F11>", self.toggle_fullscreen)
        self.root.bind("<Control-Shift-Q>", lambda _e: self.exit_app())
        self.root.bind("<Control-Shift-q>", lambda _e: self.exit_app())

        self.running = False
        self.closing = False
        self.term_requested = False
        self.sys_ok = False
        self.reader = None
        self.detector = None
        self.worker = None
        self.after_id = None
        self.last_seq = -1
        self.gesture_start = None
        self.invalid_since = None
        self.last_request_time = -COOLDOWN_SECONDS
        self.request_sent_for_gesture = False
        self.pulse_end_time = 0.0
        self.pulse_active = False
        self.gpio_state = "LOW"
        self.start_time = None
        self.photo = None
        self.last_error_text = ""
        self.cam_error_since = None
        self.stale_since = None
        self._cache = {}
        self._fps_count = 0
        self._fps_t0 = time.monotonic()
        self._rseq_mark = 0
        self._temp_t = 0.0
        self._thermal_level = 0
        self._blink = False
        self._next_start = time.monotonic() + 0.8
        self._day = date.today()

        self.state = load_state()
        self.alarms = AlarmManager(self.event)
        self.voice = VoiceAnnouncer()
        self._voice_reported = False
        self.ped_green = None
        self._ped_cand = None
        self._ped_cand_t = 0.0
        self._green_since = None
        self._last_cross_voice = 0.0
        self._wait_said = False

        self._build_ui()
        if HIDE_CURSOR:
            self._apply_cursor(self.root)
        self._refresh_counters()
        if not USE_GPIO:
            self.alarms.raise_alarm("GPIO_OFF", "GPIO dimatikan (mod ujian) - tiada output ke PLC", 4)
        self.event("EVT", f"Sistem SSCM v14 dimulakan (mod AUTO). Hari ini: {self.state['today']} permintaan. GPIO: {GPIO_BACKEND}.")
        self._render_state("MEMULAKAN", "Menyediakan kamera dan pengesan...", "start")
        self._tick()
        self._ped_loop()
        self.root.protocol("WM_DELETE_WINDOW", self.exit_app)

    # ---------- utiliti ----------
    def F(self, size, bold=False, mono=False):
        return (MONO_FONT if mono else UI_FONT, max(7, int(size * self.scale)),
                "bold" if bold else "normal")

    def set_text(self, w, text, fg=None, bg=None):
        key = (text, fg, bg)
        if self._cache.get(w) == key:
            return
        self._cache[w] = key
        kw = {"text": text}
        if fg:
            kw["fg"] = fg
        if bg:
            kw["bg"] = bg
        w.configure(**kw)

    def _apply_cursor(self, widget):
        try:
            widget.configure(cursor="none")
        except tk.TclError:
            pass
        for child in widget.winfo_children():
            self._apply_cursor(child)

    def _section(self, parent, title):
        box = tk.Frame(parent, bg=PANEL_BG, highlightbackground=LINE, highlightthickness=1)
        box.pack(fill="x", pady=(0, int(8 * self.scale)))
        tk.Label(box, text=title, font=self.F(9, True), bg=TITLE_BG, fg=MUTED,
                 anchor="w", padx=10, pady=3).pack(fill="x")
        inner = tk.Frame(box, bg=PANEL_BG)
        inner.pack(fill="x", padx=10, pady=(6, 8))
        return inner

    def _diag_row(self, parent, label, with_lamp=True):
        row = tk.Frame(parent, bg=PANEL_BG)
        row.pack(fill="x", pady=1)
        lamp = None
        if with_lamp:
            lamp = Lamp(row, int(12 * self.scale), PANEL_BG)
            lamp.c.pack(side="left", padx=(0, 8))
        tk.Label(row, text=label, font=self.F(10), bg=PANEL_BG, fg=MUTED).pack(side="left")
        val = tk.Label(row, text="-", font=self.F(10, True, True), bg=PANEL_BG, fg=TEXT)
        val.pack(side="right")
        return lamp, val

    # ---------- binaan UI ----------
    def _build_ui(self):
        r = self.root
        r.grid_columnconfigure(0, weight=1)
        r.grid_rowconfigure(2, weight=1)

        # Header
        header = tk.Frame(r, bg=HEADER_BG)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)
        brand = tk.Frame(header, bg=HEADER_BG)
        brand.grid(row=0, column=0, sticky="w", padx=16, pady=6)
        tk.Label(brand, text="SSCM", font=self.F(20, True), bg=HEADER_BG, fg=TEXT).pack(anchor="w")
        tk.Label(brand, text=f"SMART SCHOOL CROSSING MANAGEMENT  |  {SITE_NAME}",
                 font=self.F(8, True), bg=HEADER_BG, fg=MUTED).pack(anchor="w")
        centre = tk.Frame(header, bg=HEADER_BG)
        centre.grid(row=0, column=1)
        self.pill = tk.Label(centre, text="MEMULAKAN", font=self.F(13, True), bg=STEEL,
                             fg=TEXT, padx=26, pady=6)
        self.pill.pack(side="left")
        tk.Label(centre, text="MOD: AUTO", font=self.F(10, True), bg=HEADER_BG, fg=MUTED,
                 padx=14).pack(side="left")
        rh = tk.Frame(header, bg=HEADER_BG)
        rh.grid(row=0, column=2, sticky="e", padx=16)
        self.clock_label = tk.Label(rh, text="--", font=self.F(15, True, True), bg=HEADER_BG, fg=TEXT)
        self.clock_label.pack(anchor="e")
        self.temp_label = tk.Label(rh, text="CPU --", font=self.F(9, False, True), bg=HEADER_BG, fg=MUTED)
        self.temp_label.pack(anchor="e")

        # Sepanduk alarm
        self.banner = tk.Label(r, text="TIADA ALARM AKTIF", font=self.F(12, True), anchor="w",
                               bg=BANNER_OK, fg=MUTED, padx=16, pady=5)
        self.banner.grid(row=1, column=0, sticky="ew")

        # Utama
        main = tk.Frame(r, bg=APP_BG)
        main.grid(row=2, column=0, sticky="nsew", padx=10, pady=8)
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=3)
        main.grid_columnconfigure(1, weight=1, minsize=int(370 * self.scale))

        cam = tk.Frame(main, bg=PANEL_BG, highlightbackground=LINE, highlightthickness=1)
        cam.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(cam, text="PANDANGAN PROSES  -  KAMERA LANGSUNG", font=self.F(9, True),
                 bg=TITLE_BG, fg=MUTED, anchor="w", padx=10, pady=3).pack(fill="x")
        self.video_holder = tk.Frame(cam, bg=VIDEO_BG)
        self.video_holder.pack(fill="both", expand=True, padx=8, pady=8)
        self.video_label = tk.Label(self.video_holder, bg=VIDEO_BG, fg=MUTED,
                                    text="Memulakan sistem...", font=self.F(13))
        self.video_label.place(relx=0.5, rely=0.5, anchor="center")
        self.hand_info = tk.Label(cam, text="Tangan: -", font=self.F(10, False, True),
                                  bg=PANEL_BG, fg=TEXT, anchor="w", padx=10)
        self.hand_info.pack(fill="x", pady=(0, 8))

        right = tk.Frame(main, bg=APP_BG)
        right.grid(row=0, column=1, sticky="nsew")

        # Status lintasan
        sec = self._section(right, "STATUS LINTASAN")
        self.state_box = tk.Frame(sec, bg=IDLE_BG)
        self.state_box.pack(fill="x")
        self.state_big = tk.Label(self.state_box, text="SEDIA", font=self.F(22, True),
                                  bg=IDLE_BG, fg=TEXT, pady=int(8 * self.scale))
        self.state_big.pack(fill="x")
        self.state_detail = tk.Label(self.state_box, text="", font=self.F(10), bg=IDLE_BG,
                                     fg=TEXT, pady=2)
        self.state_detail.pack(fill="x")
        self.state_bar = Bar(sec, int(8 * self.scale), "#23272B")
        self.state_bar.c.pack(fill="x", pady=(6, 0))

        # Output PLC
        sec = self._section(right, "I/O PLC  (GPIO17 > ISOLATION > OMRON)")
        orow = tk.Frame(sec, bg=PANEL_BG)
        orow.pack(fill="x")
        self.out_lamp = Lamp(orow, int(26 * self.scale), PANEL_BG)
        self.out_lamp.c.pack(side="left", padx=(0, 10))
        self.out_label = tk.Label(orow, text="OFF", font=self.F(20, True), bg=PANEL_BG, fg=MUTED)
        self.out_label.pack(side="left")
        self.pulse_label = tk.Label(orow, text="", font=self.F(10, False, True), bg=PANEL_BG, fg=MUTED)
        self.pulse_label.pack(side="right")
        self.ped_lamp, self.ped_val = self._diag_row(sec, "Input PLC: pejalan kaki")

        # Kiraan
        sec = self._section(right, "KIRAAN PERMINTAAN")
        _, self.cnt_today = self._diag_row(sec, "Hari ini", False)
        _, self.cnt_total = self._diag_row(sec, "Jumlah keseluruhan", False)
        _, self.cnt_last = self._diag_row(sec, "Permintaan terakhir", False)

        # Diagnostik
        sec = self._section(right, "DIAGNOSTIK")
        self.cam_lamp, self.cam_val = self._diag_row(sec, "Kamera")
        self.det_lamp, self.det_val = self._diag_row(sec, "Pengesan")
        self.face_lamp, self.face_val = self._diag_row(sec, "Mask muka")
        self.gpio_lamp, self.gpio_val = self._diag_row(sec, "GPIO")
        self.voice_lamp, self.voice_val = self._diag_row(sec, "Suara")
        _, self.fps_val = self._diag_row(sec, "FPS paparan / kesan", False)
        _, self.cpu_val = self._diag_row(sec, "Suhu CPU", False)

        # Log peristiwa
        logf = tk.Frame(r, bg=PANEL_BG, height=int(100 * self.scale),
                        highlightbackground=LINE, highlightthickness=1)
        logf.grid(row=3, column=0, sticky="ew", padx=10)
        logf.pack_propagate(False)
        tk.Label(logf, text="LOG PERISTIWA & ALARM", font=self.F(9, True), bg=TITLE_BG,
                 fg=MUTED, anchor="w", padx=10, pady=2).pack(fill="x")
        self.log_box = tk.Text(logf, bg="#24282C", fg="#C8CED4", relief="flat",
                               font=self.F(9, False, True), state="disabled", wrap="word",
                               padx=8, pady=4)
        self.log_box.pack(fill="both", expand=True)
        self.log_box.tag_configure("EVT", foreground="#C8CED4")
        self.log_box.tag_configure("RTN", foreground=OK)
        for p, (_n, bg, _fg, _alt) in ALARM_STYLE.items():
            self.log_box.tag_configure(f"ALM{p}", foreground=bg)

        # Kaki
        foot = tk.Frame(r, bg=HEADER_BG)
        foot.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        tk.Label(foot, text="SSCM v14  |  MOD AUTO - tiada kawalan operator diperlukan",
                 font=self.F(8), bg=HEADER_BG, fg=MUTED, padx=12, pady=3).pack(side="left")
        self.runtime_label = tk.Label(foot, text="Uptime 00:00:00", font=self.F(8, False, True),
                                      bg=HEADER_BG, fg=MUTED, padx=12)
        self.runtime_label.pack(side="right")
        tk.Label(foot, text="Penyelenggaraan: Ctrl+Shift+Q keluar  |  F11 skrin penuh",
                 font=self.F(8), bg=HEADER_BG, fg=MUTED).pack(side="right")

    # ---------- log / alarm ----------
    def event(self, kind, message, prio=0):
        ts = datetime.now().strftime("%H:%M:%S")
        tag = f"ALM{prio}" if kind == "ALM" and prio in ALARM_STYLE else kind
        try:
            self.log_box.configure(state="normal")
            self.log_box.insert("end", f"{ts}  {kind}  {message}\n", tag)
            self.log_box.see("end")
            lines = int(self.log_box.index("end-1c").split(".")[0])
            if lines > 200:
                self.log_box.delete("1.0", f"{lines - 150}.0")
            self.log_box.configure(state="disabled")
        except tk.TclError:
            pass
        _FILE_LOG.info("%s %s", kind, message)
        print(f"[{ts}] {kind} {message}", flush=True)

    def log(self, message):
        self.event("EVT", message)

    def _update_banner(self):
        top = self.alarms.top()
        if top is None:
            self.set_text(self.banner, "TIADA ALARM AKTIF", fg=MUTED, bg=BANNER_OK)
            return
        name, bg, fg, alt = ALARM_STYLE[top["prio"]]
        more = self.alarms.count() - 1
        text = f"P{top['prio']} {name}   |   {top['text']}" + (f"   (+{more} lagi)" if more > 0 else "")
        if top["prio"] <= 2 and self._blink:
            self.set_text(self.banner, text, fg="#FFFFFF", bg=alt)
        else:
            self.set_text(self.banner, text, fg=fg, bg=bg)

    def _update_pill(self):
        if not self.running:
            self.set_text(self.pill, "MEMULAKAN", fg=TEXT, bg=STEEL)
        elif self.sys_ok:
            self.set_text(self.pill, "BERJALAN", fg="#FFFFFF", bg="#2E7D55")
        else:
            self.set_text(self.pill, "TIDAK SEDIA", fg="#FFFFFF", bg=RED)

    def _render_state(self, name, detail, kind, frac=0.0):
        bg, fg, bar = STATE_STYLE[kind]
        self.set_text(self.state_big, name, fg=fg, bg=bg)
        self.set_text(self.state_detail, detail, fg=fg, bg=bg)
        if self._cache.get(self.state_box) != bg:
            self._cache[self.state_box] = bg
            self.state_box.configure(bg=bg)
        self.state_bar.set(frac, bar if kind != "fault" else RED)

    def _ped_loop(self):
        """Baca isyarat hijau pejalan kaki daripada PLC (jika disambung) + suara melintas."""
        if self.closing:
            return
        raw = read_ped_green()
        now = time.monotonic()
        if raw is None:
            self.ped_lamp.set(LAMP_OFF)
            self.set_text(self.ped_val, "TIDAK DISAMBUNG" if GPIO_PED_GREEN_PIN is None else "TIADA GPIO")
        else:
            if raw != self._ped_cand:
                self._ped_cand = raw
                self._ped_cand_t = now
            elif raw != self.ped_green and now - self._ped_cand_t >= PED_GREEN_DEBOUNCE:
                first = self.ped_green is None
                self.ped_green = raw
                if raw:
                    self._green_since = now
                    self._last_cross_voice = now
                else:
                    self._green_since = None
                if not first:
                    if raw:
                        self.event("EVT", "Isyarat pejalan kaki PLC: HIJAU - sila melintas.")
                        self.voice.say("cross", interrupt=True, max_age=2.0)
                    else:
                        self.event("EVT", "Isyarat pejalan kaki PLC: MERAH.")
                        self.voice.say("stop", interrupt=True, max_age=2.0)
            if (self.ped_green and VOICE_CROSS_REPEAT_SECONDS > 0
                    and now - self._last_cross_voice >= VOICE_CROSS_REPEAT_SECONDS):
                self._last_cross_voice = now
                self.voice.say("cross_repeat", max_age=2.0)
            if self.ped_green is not None:
                self.ped_lamp.set(OK if self.ped_green else RED)
                self.set_text(self.ped_val, "HIJAU" if self.ped_green else "MERAH")
        self.root.after(100, self._ped_loop)

    def _refresh_counters(self):
        self.set_text(self.cnt_today, str(self.state["today"]))
        self.set_text(self.cnt_total, str(self.state["total"]))
        self.set_text(self.cnt_last, str(self.state["last"]))

    # ---------- paparan ----------
    def toggle_fullscreen(self, _e=None):
        self.fullscreen = not self.fullscreen
        self.root.attributes("-fullscreen", self.fullscreen)

    def _update_thermal(self, t):
        level = 2 if t >= THERMAL_HARD else (1 if t >= THERMAL_SOFT else 0)
        if level == 2:
            self.alarms.raise_alarm("CPU_HOT", f"Suhu CPU sangat tinggi ({t:.0f} C) - FPS pengesanan diturunkan", 2)
        elif level == 1:
            self.alarms.raise_alarm("CPU_HOT", f"Suhu CPU tinggi ({t:.0f} C) - FPS pengesanan dikurangkan", 3)
        else:
            self.alarms.clear("CPU_HOT")
        self._thermal_level = level
        if self.worker is not None:
            self.worker.fps_limit = (DETECT_MAX_FPS, THROTTLE_FPS_SOFT, THROTTLE_FPS_HARD)[level]

    def _update_voice_status(self):
        v = self.voice
        if not v.enabled:
            self.voice_lamp.set(LAMP_OFF)
            self.set_text(self.voice_val, "DIMATIKAN")
            return
        if not v.ready:
            self.voice_lamp.set(LAMP_OFF)
            self.set_text(self.voice_val, "MENYEDIAKAN")
            return
        if not self._voice_reported:
            self._voice_reported = True
            self.event("EVT", v.summary)
        if v.available:
            self.alarms.clear("VOICE")
            self.voice_lamp.set(OK)
            self.set_text(self.voice_val, "SEDIA")
        else:
            self.alarms.raise_alarm("VOICE", "Suara tidak tersedia - pasang espeak-ng dan alsa-utils", 4)
            self.voice_lamp.set(YELLOW)
            self.set_text(self.voice_val, "TIADA")

    def _tick(self):
        if self.closing:
            return
        if self.term_requested:
            self.shutdown()
            return
        now_dt = datetime.now()
        self.set_text(self.clock_label, now_dt.strftime("%d-%m-%Y  %H:%M:%S"))

        # reset kiraan harian automatik (tengah malam)
        if now_dt.date() != self._day:
            self._day = now_dt.date()
            self.state["date"] = self._day.isoformat()
            self.state["today"] = 0
            save_state(self.state)
            self._refresh_counters()
            self.event("EVT", "Kiraan harian direset (hari baharu).")

        if self.start_time is not None and self.running:
            e = max(0, int(time.monotonic() - self.start_time))
            h, rem = divmod(e, 3600)
            m, s = divmod(rem, 60)
            self.set_text(self.runtime_label, f"Uptime {h:02d}:{m:02d}:{s:02d}")

        now = time.monotonic()
        if now - self._temp_t >= 2.0:
            self._temp_t = now
            t = read_cpu_temp()
            if t is not None:
                colour = RED if t >= THERMAL_HARD else (YELLOW if t >= THERMAL_SOFT else MUTED)
                self.set_text(self.temp_label, f"CPU {t:.1f} C", fg=colour)
                self.set_text(self.cpu_val, f"{t:.1f} C", fg=colour if colour != MUTED else TEXT)
                self._update_thermal(t)
            else:
                self.set_text(self.cpu_val, "N/A")

        self._blink = not self._blink
        self._update_banner()
        self._update_pill()
        self._update_voice_status()

        # penyelia: mula/mula semula sistem secara automatik
        if not self.running and not self.closing and now >= self._next_start:
            self.start_system()

        self.root.after(500, self._tick)

    # ---------- kawalan gelung ----------
    def _cancel_loop(self):
        if self.after_id is not None:
            try:
                self.root.after_cancel(self.after_id)
            except Exception:
                pass
            self.after_id = None

    def _schedule(self, ms):
        if self.running and not self.closing:
            self._cancel_loop()
            self.after_id = self.root.after(max(1, int(ms)), self.process_frame)

    def _on_detector_ready(self):
        det = self.detector
        self.set_text(self.det_val, det.name)
        self.det_lamp.set(OK)
        self.set_text(self.face_val, "AKTIF" if det.masker.enabled else "MATI")
        self.face_lamp.set(OK if det.masker.enabled else LAMP_OFF)
        self.alarms.clear("FALLBACK")
        if det.name == "WARNA KULIT":
            self.alarms.raise_alarm("FALLBACK", "Mod fallback warna kulit - ketepatan rendah. " + (MP_NOTE or "MediaPipe tiada"), 3)
        elif det.name == "HANDS (JARI)":
            self.alarms.raise_alarm("FALLBACK", "Guna MediaPipe Hands (model Gesture Recognizer tiada)", 4)
        self.event("EVT", f"Pengesan tangan: {det.name}")

    def start_system(self):
        if self.running or self.closing:
            return
        try:
            cap = open_camera()
        except Exception as exc:
            self.alarms.raise_alarm("CAM_FAULT", "KAMERA TIDAK DIJUMPAI / TERPUTUS", 1)
            self.cam_lamp.set(RED)
            self.set_text(self.cam_val, "RALAT")
            self._render_state("TIDAK SEDIA", "Menunggu kamera disambung...", "fault")
            self.sys_ok = False
            self._next_start = time.monotonic() + START_RETRY_SECONDS
            if str(exc) != self.last_error_text:
                self.last_error_text = str(exc)
                self.event("EVT", f"Kamera belum sedia: {exc}")
            return
        try:
            self.set_text(self.video_label, "Memuatkan model pengesanan...")
            self.root.update_idletasks()
            self.detector = create_detector(self.log)
            self._on_detector_ready()
            self.worker = DetectionWorker(self.detector)
            self.reader = CameraReader(cap)
            self.last_seq = -1
            self.gesture_start = None
            self.invalid_since = None
            self.cam_error_since = None
            self.stale_since = None
            self.request_sent_for_gesture = False
            self.running = True
            self.sys_ok = True
            self.start_time = time.monotonic()
            self._fps_count = 0
            self._fps_t0 = time.monotonic()
            self._rseq_mark = 0
            gpio_low()
            self.pulse_active = False
            self.gpio_state = "LOW"
            self.last_error_text = ""
            self.alarms.clear("CAM_FAULT")
            self.alarms.clear("SYS_START")
            self.event("EVT", "Sistem AKTIF - kamera dan pengesan berjaya dimulakan.")
            self._schedule(10)
        except Exception as exc:
            try:
                cap.release()
            except Exception:
                pass
            if self.worker is not None:
                self.worker.stop()
                self.worker = None
            if self.detector is not None:
                self.detector.close()
                self.detector = None
            self.running = False
            self.sys_ok = False
            traceback.print_exc()
            self.alarms.raise_alarm("SYS_START", f"Sistem gagal dimulakan: {exc}", 2)
            self._render_state("TIDAK SEDIA", "Mencuba semula secara automatik...", "fault")
            self._next_start = time.monotonic() + START_RETRY_SECONDS

    def process_frame(self):
        self.after_id = None
        if not self.running or self.closing:
            return
        t0 = time.perf_counter()
        try:
            self._process_frame_inner()
        except Exception as exc:
            gpio_low()
            self.pulse_active = False
            self.gpio_state = "LOW"
            traceback.print_exc()
            tb = traceback.extract_tb(exc.__traceback__)[-1]
            text = f"{type(exc).__name__}: {exc} (baris {tb.lineno}, {tb.name})"
            if text != self.last_error_text:
                self.last_error_text = text
                self.event("EVT", f"Ralat frame: {text}")
        finally:
            elapsed = (time.perf_counter() - t0) * 1000.0
            self._schedule(TARGET_FRAME_MS - elapsed)

    def _camera_error(self, now):
        self.sys_ok = False
        self.alarms.raise_alarm("CAM_FAULT", "KAMERA TERPUTUS - tiada frame diterima", 1)
        self.cam_lamp.set(RED)
        self.set_text(self.cam_val, "RALAT")
        self._render_state("TIDAK SEDIA", "Kamera terputus - output PLC dikunci LOW", "fault")
        gpio_low()
        self.pulse_active = False
        self.gpio_state = "LOW"
        self._render_output(now)
        if self.cam_error_since is None:
            self.cam_error_since = now
        elif now - self.cam_error_since > CAMERA_RESTART_SECONDS:
            self.cam_error_since = now
            self._restart_camera()

    def _restart_camera(self):
        self.event("EVT", "Cuba sambung semula kamera...")
        try:
            if self.reader is not None:
                self.reader.stop()
                self.reader = None
            self.reader = CameraReader(open_camera())
            self.last_seq = -1
            self.event("EVT", "Kamera bersambung semula.")
        except Exception as exc:
            self.event("EVT", f"Sambung semula kamera gagal: {exc}")

    def _restart_detector(self):
        self.event("EVT", "Watchdog: pengesan dimulakan semula.")
        try:
            if self.worker is not None:
                self.worker.stop()
                self.worker = None
            if self.detector is not None:
                self.detector.close()
                self.detector = None
            self.detector = create_detector(self.log)
            self._on_detector_ready()
            self.worker = DetectionWorker(self.detector)
            self.stale_since = time.monotonic()
        except Exception as exc:
            self.alarms.raise_alarm("SYS_START", f"Restart pengesan gagal: {exc}", 2)
            self.stop_system()
            self._next_start = time.monotonic() + START_RETRY_SECONDS

    def _render_output(self, now):
        high = self.gpio_state == "HIGH"
        self.out_lamp.set(OK if high else LAMP_OFF)
        self.set_text(self.out_label, "ON" if high else "OFF", fg=OK if high else MUTED)
        if self.pulse_active:
            self.set_text(self.pulse_label, f"Pulse {max(0, self.pulse_end_time - now):.1f} s", fg=TEXT)
        else:
            self.set_text(self.pulse_label, "", fg=MUTED)
        if USE_GPIO and GPIO is not None:
            self.gpio_lamp.set(RED if self.alarms.is_active("GPIO_FAULT") else OK)
            self.set_text(self.gpio_val, "SEDIA")
        else:
            self.gpio_lamp.set(LAMP_OFF)
            self.set_text(self.gpio_val, "DIMATIKAN")

    def _fire_request(self, now):
        self.request_sent_for_gesture = True
        try:
            gpio_high()
            self.pulse_active = True
            self.pulse_end_time = now + PULSE_SECONDS
            self.gpio_state = "HIGH"
            self.last_request_time = now
            self.alarms.clear("GPIO_FAULT")
            self.state["today"] += 1
            self.state["total"] += 1
            self.state["last"] = datetime.now().strftime("%H:%M:%S")
            self.state["date"] = date.today().isoformat()
            save_state(self.state)
            self._refresh_counters()
            self.event("EVT", f"Permintaan lintasan #{self.state['today']} dihantar ke PLC (GPIO17).")
            if not self.ped_green:
                self.voice.say("request", max_age=5.0)
        except Exception as exc:
            gpio_low()
            self.pulse_active = False
            self.gpio_state = "LOW"
            self.alarms.raise_alarm("GPIO_FAULT", f"Ralat output GPIO17: {exc}", 1)
            self.voice.say("fault", max_age=5.0, min_interval=10.0)

    def _process_frame_inner(self):
        now = time.monotonic()
        frame, seq, age = self.reader.get() if self.reader is not None else (None, -1, 999)

        if frame is None or age > CAMERA_TIMEOUT:
            self._camera_error(now)
            return
        if self.cam_error_since is not None or self.alarms.is_active("CAM_FAULT"):
            self.cam_error_since = None
            self.alarms.clear("CAM_FAULT")
        self.cam_lamp.set(OK)
        self.set_text(self.cam_val, "ONLINE")

        if self.pulse_active and now >= self.pulse_end_time:
            gpio_low()
            self.pulse_active = False
            self.gpio_state = "LOW"
            self.event("EVT", "Denyutan GPIO17 selesai; output kembali LOW.")

        if seq == self.last_seq:
            return
        self.last_seq = seq
        self._fps_count += 1

        frame = cv2.flip(frame, 1)
        if frame.shape[1] != FRAME_WIDTH or frame.shape[0] != FRAME_HEIGHT:
            frame = cv2.resize(frame, (FRAME_WIDTH, FRAME_HEIGHT))

        # ---- Thread pengesanan ----
        if self.worker.wants_frame():
            self.worker.submit(frame.copy())
        result, rseq, rtime = self.worker.latest()
        stale = rtime is None or (now - rtime) > RESULT_MAX_AGE
        if stale:
            if self.stale_since is None:
                self.stale_since = now
            result = empty_result()
        else:
            self.stale_since = None
            self.alarms.clear("DET_STALL")
        stale_s = 0.0 if self.stale_since is None else now - self.stale_since
        det_fault = stale_s > DETECTOR_FAULT_SECONDS
        if det_fault:
            self.alarms.raise_alarm("DET_STALL", "PENGESAN TERHENTI / LAMBAT - menunggu pulih", 2)
            self.det_lamp.set(RED)
            if stale_s > DETECTOR_RESTART_SECONDS:
                self._restart_detector()
                return
        else:
            self.det_lamp.set(OK)
        self.sys_ok = not det_fault

        if self.worker.error and self.worker.error != self.last_error_text:
            self.last_error_text = self.worker.error
            self.event("EVT", f"Ralat pengesan: {self.worker.error}")

        if now - self._fps_t0 >= 1.0:
            dt = now - self._fps_t0
            self.set_text(self.fps_val,
                          f"{self._fps_count / dt:.0f} / {(rseq - self._rseq_mark) / dt:.0f}  ({self.worker.detect_ms:.0f} ms)")
            self._fps_count = 0
            self._rseq_mark = rseq
            self._fps_t0 = now

        raw_valid = result["valid"] and not stale
        total = result["total"]
        hands = result["hands"]
        self.detector.draw(frame, result)
        self.detector.masker.draw(frame)

        # ---- Logik gesture (auto-reset bila tangan diturunkan) ----
        if raw_valid:
            self.invalid_since = None
            valid = True
        else:
            if self.invalid_since is None:
                self.invalid_since = now
            valid = (self.gesture_start is not None and not stale
                     and (now - self.invalid_since) <= MISS_GRACE_SECONDS)

        if not valid:
            self.gesture_start = None
            self.request_sent_for_gesture = False
            self._wait_said = False
        elif self.gesture_start is None:
            self.gesture_start = now

        stable_time = 0.0 if self.gesture_start is None else now - self.gesture_start
        cool_remain = max(0.0, COOLDOWN_SECONDS - (now - self.last_request_time))
        in_cool = cool_remain > 0

        if (valid and not self.request_sent_for_gesture and not det_fault
                and stable_time >= STABLE_SECONDS and not in_cool):
            self._fire_request(now)
            cool_remain = max(0.0, COOLDOWN_SECONDS - (now - self.last_request_time))
            in_cool = cool_remain > 0

        if (valid and in_cool and not self.request_sent_for_gesture
                and stable_time >= STABLE_SECONDS and not self._wait_said):
            self._wait_said = True
            if not self.ped_green:
                self.voice.say("wait", min_interval=8.0, max_age=3.0)

        # ---- Status lintasan ----
        if self.ped_green:
            self._render_state("MELINTAS", "Isyarat pejalan kaki HIJAU - sila melintas", "sent")
        elif det_fault:
            self._render_state("TIDAK SEDIA", "Pengesan bermasalah - tiada permintaan diterima", "fault")
        elif self.pulse_active:
            self._render_state("DIHANTAR", "Denyutan permintaan ke PLC", "sent",
                               1.0 - max(0, self.pulse_end_time - now) / PULSE_SECONDS)
        elif valid and self.request_sent_for_gesture:
            self._render_state("TURUNKAN TANGAN", "Permintaan telah diterima", "cool",
                               cool_remain / COOLDOWN_SECONDS)
        elif valid and in_cool:
            self._render_state("COOLDOWN", f"Permintaan seterusnya dalam {cool_remain:.0f} s", "cool",
                               cool_remain / COOLDOWN_SECONDS)
        elif valid:
            self._render_state("MENGESAN", "Tahan tapak tangan terbuka...", "detect",
                               stable_time / STABLE_SECONDS)
        elif in_cool:
            self._render_state("COOLDOWN", f"Permintaan seterusnya dalam {cool_remain:.0f} s", "cool",
                               cool_remain / COOLDOWN_SECONDS)
        else:
            self._render_state("SEDIA", "Menunggu permintaan lintasan", "idle")

        # ---- Maklumat tangan & output ----
        if hands:
            side = {"Left": "Kiri", "Right": "Kanan"}.get(hands[0]["side"], "?")
            lab = result["label"] or "-"
            self.set_text(self.hand_info,
                          f"Tangan: {side}   |   Jari: {total}   |   Gesture: {lab} ({result['score']:.2f})")
        elif stale:
            self.set_text(self.hand_info, "Tangan: - (menunggu pengesan)")
        else:
            self.set_text(self.hand_info, "Tangan: - (tiada)")
        self._render_output(now)

        # ---- Overlay + paparan ----
        draw_overlay(frame, total, self.gpio_state)
        hw = self.video_holder.winfo_width()
        hh = self.video_holder.winfo_height()
        if hw > 80 and hh > 80:
            scale = min(hw / FRAME_WIDTH, hh / FRAME_HEIGHT, MAX_DISPLAY_SCALE)
            dw, dh = int(FRAME_WIDTH * scale), int(FRAME_HEIGHT * scale)
            if (dw, dh) != (FRAME_WIDTH, FRAME_HEIGHT):
                frame = cv2.resize(frame, (dw, dh), interpolation=cv2.INTER_LINEAR)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        self.photo = ImageTk.PhotoImage(image=Image.fromarray(rgb))
        self.video_label.configure(image=self.photo, text="")

    def stop_system(self):
        self._cancel_loop()
        gpio_low()
        self.pulse_active = False
        self.gpio_state = "LOW"
        was_running = self.running
        self.running = False
        if self.worker is not None:
            self.worker.stop()
            self.worker = None
        if self.reader is not None:
            self.reader.stop()
            self.reader = None
        if self.detector is not None:
            self.detector.close()
            self.detector = None
        if was_running:
            self.cam_lamp.set(LAMP_OFF)
            self.det_lamp.set(LAMP_OFF)
            self.set_text(self.cam_val, "OFF")
            self.set_text(self.det_val, "-")
            self.set_text(self.hand_info, "Tangan: -")
            self.video_label.configure(image="", text="Sistem dihentikan")
            self.photo = None
            self._render_output(time.monotonic())
            self._render_state("MEMULAKAN", "Sistem dimulakan semula...", "start")
            self.event("EVT", "Sistem dihentikan; kamera ditutup dan GPIO17 LOW.")

    # ---------- penyelenggaraan sahaja ----------
    def exit_app(self):
        if self.closing:
            return
        if CONFIRM_EXIT and not messagebox.askyesno(
                "SSCM - Penyelenggaraan", "Keluar daripada program SSCM?\nPengesanan lintasan akan berhenti."):
            return
        self.shutdown()

    def shutdown(self):
        if self.closing:
            return
        self.event("EVT", "Sistem SSCM dimatikan.")
        self.voice.stop()
        self.stop_system()
        self._cancel_loop()
        self.closing = True
        gpio_low()
        try:
            self.root.destroy()
        except Exception:
            pass


# ------------------------------------------------------------
# 8. FUNGSI UTAMA
# ------------------------------------------------------------
def main():
    if "--check-mediapipe" in sys.argv:
        try:
            os.remove(_MP_PROBE_FILE)
        except OSError:
            pass
        ok, note = probe_mediapipe()
        if ok:
            if not os.path.isfile(MODEL_PATH):
                download_model(print)
            ok = mediapipe_native_ok(print)
            note = f"MediaPipe {_mediapipe_version()} OK (pustaka natif berjaya dimuat)" if ok else MP_NOTE
        print("MEDIAPIPE", "OK" if ok else "TIDAK BOLEH GUNA", "-", note)
        return
    if "--test-voice" in sys.argv:
        v = VoiceAnnouncer()
        while not v.ready:
            time.sleep(0.2)
        print(v.summary)
        for k, txt in VOICE_PHRASES.items():
            print("Main:", k, "->", txt, flush=True)
            v._play(k)
        v.stop()
        return
    ensure_single_instance()
    setup_file_log()
    init_gpio()

    root = tk.Tk()
    app = None

    def on_tk_error(exc, val, tb):
        gpio_low()
        traceback.print_exception(exc, val, tb)
        _FILE_LOG.info("EVT Ralat UI: %s: %s", getattr(exc, "__name__", exc), val)

    root.report_callback_exception = on_tk_error
    try:
        app = SSCMApp(root)

        def on_term(*_):
            gpio_low()
            if app is not None:
                app.term_requested = True

        try:
            signal.signal(signal.SIGTERM, on_term)
            signal.signal(signal.SIGINT, on_term)
        except Exception:
            pass

        root.mainloop()
    finally:
        gpio_low()
        if GPIO is not None:
            try:
                GPIO.cleanup()
            except Exception:
                pass


if __name__ == "__main__":
    main()
