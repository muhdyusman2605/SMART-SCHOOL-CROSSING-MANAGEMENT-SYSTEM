#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_voice.py - Jana suara SEMULA JADI (Bahasa Melayu) untuk SSCM.

Jalankan pada komputer yang ADA INTERNET, sekali sahaja. Pi tidak perlukan internet.

    pip install edge-tts
    python make_voice.py                              # suara perempuan (Yasmin)
    python make_voice.py --voice ms-MY-OsmanNeural    # suara lelaki
    python make_voice.py --rate -10%                  # lebih perlahan
    python make_voice.py --engine gtts                # alternatif (pip install gTTS)

Hasil: folder voice/ bersebelahan sscm_v14.py. Salin folder itu ke Pi.
  - Jika ffmpeg ada : WAV 44.1 kHz, kenyaringan diseragamkan, ada senyap awal
                      (supaya suku kata pertama tidak terpotong oleh amplifier Pi).
  - Jika tiada ffmpeg: MP3 (pada Pi: sudo apt install mpg123).
Teks diambil terus daripada VOICE_PHRASES dalam sscm_v14.py (satu sumber sahaja).
"""
import argparse
import ast
import asyncio
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load_phrases(src):
    with open(src, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "VOICE_PHRASES"
                                                for t in node.targets):
            return ast.literal_eval(node.value)
    raise SystemExit("VOICE_PHRASES tidak dijumpai dalam " + src)


async def synth_edge(text, voice, rate, out):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate).save(out)


def synth_gtts(text, out):
    from gtts import gTTS
    gTTS(text, lang="ms").save(out)


def main():
    ap = argparse.ArgumentParser(description="Jana suara Melayu untuk SSCM")
    ap.add_argument("--engine", choices=["edge", "gtts"], default="edge")
    ap.add_argument("--voice", default="ms-MY-YasminNeural")
    ap.add_argument("--rate", default="-5%")
    ap.add_argument("--src", default=os.path.join(HERE, "sscm_v14.py"))
    ap.add_argument("--out", default=os.path.join(HERE, "voice"))
    a = ap.parse_args()

    if a.engine == "edge":
        try:
            import edge_tts  # noqa: F401
        except ImportError:
            raise SystemExit("Pasang dahulu:  pip install edge-tts")
    else:
        try:
            import gtts  # noqa: F401
        except ImportError:
            raise SystemExit("Pasang dahulu:  pip install gTTS")

    phrases = load_phrases(a.src)
    os.makedirs(a.out, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg")
    made = []
    for key, text in phrases.items():
        mp3 = os.path.join(a.out, key + ".mp3")
        print(f"[{key}] {text}")
        try:
            if a.engine == "edge":
                asyncio.run(synth_edge(text, a.voice, a.rate, mp3))
            else:
                synth_gtts(text, mp3)
        except Exception as exc:
            raise SystemExit(f"Gagal menjana '{key}' (perlukan internet): {exc}")
        if ffmpeg:
            wav = os.path.join(a.out, key + ".wav")
            subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error", "-i", mp3, "-ac", "1", "-ar", "44100",
                 "-af", "highpass=f=100,loudnorm=I=-16:TP=-1.5:LRA=7,adelay=250:all=1,apad=pad_dur=0.2",
                 "-sample_fmt", "s16", wav], check=True)
            os.remove(mp3)
            made.append(wav)
        else:
            made.append(mp3)
    print("\nSiap:", len(made), "fail dalam", a.out)
    if not ffmpeg:
        print("Nota: ffmpeg tiada -> fail MP3. Pada Pi pasang:  sudo apt install mpg123")
    print("Salin folder 'voice' ke Pi (sebelah sscm_v14.py), kemudian:  python3 sscm_v14.py --test-voice")


if __name__ == "__main__":
    main()
