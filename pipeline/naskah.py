#!/usr/bin/env python3
"""
Modul 2: NASKAH (Write · Naskah V0 & Scene Graph Planner)
---------------------------------------------------------
Menyusun naskah per kalimat (`ep02-p46.txt`) beserta pemetaan scene kamera 2D,
node aktif, highlight kata kunci, serta kamus fonetik Bahasa Indonesia untuk
koreksi otomatis saat proses Dengar Ulang (Whisper QA).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

# Kamus fonetik Bahasa Indonesia untuk istilah teknis & akronim
# Digunakan oleh agen saat melakukan auto-retake kalimat yang salah ucap
PHONETIC_DICTIONARY: dict[str, str] = {
    "A.I.": "E-I",
    "AI": "E-I",
    "Claude Code": "Klod Kod",
    "VoiceStudio": "Vois Studio",
    "ElevenLabs": "Ileven Lebs",
    "Whisper": "Wisper",
    "FFmpeg": "Ef Ef Empeg",
    "Remotion": "Rimosyen",
    "HyperFrames": "Haiper Frems",
    "WebSearch": "Web Sers",
    "B2B": "Bi Tu Bi",
    "WIB": "We I Be",
    "OJK": "O Je Ka",
    "BPS": "Be Pe Es",
    "IDC": "Ai Di Si",
    "HTTP": "Ha Te Te Pe",
}


def apply_phonetic_normalization(text: str) -> str:
    """Normalisasi teks ke ejaan fonetik Bahasa Indonesia agar pengucapan TTS presisi."""
    out = text
    for raw, phonetic in PHONETIC_DICTIONARY.items():
        pattern = re.compile(r"\b" + re.escape(raw) + r"\b", flags=re.IGNORECASE)
        out = pattern.sub(phonetic, out)
    # Tambahkan jeda napas halus di akhir kalimat agar suku kata terakhir tidak terpotong
    out = out.strip()
    if not out.endswith("..."):
        out = out + " ..."
    return out


def build_playbook46_scenes(research: dict[str, Any]) -> list[dict[str, Any]]:
    """Susun 9 adegan presisi sesuai alur @jasthink_ B2B Playbook Part 46."""
    return [
        {
            "scene_id": "s01_intro",
            "node_focus": "orchestrator",
            "camera": {"x": 0, "y": 0, "zoom": 1.0},
            "display_text": "Satu tim konten, isinya cuma satu agen. Gimana cara kerjanya?",
            "tts_raw_text": "Satu tim konten, isinya cuma satu agen. Gimana cara kerjanya?",
            "tts_phonetic_text": "Satu tim konten, isinya cuma satu agen. Gimana cara kerjanya? ...",
            "highlight_words": ["Satu", "agen.", "kerjanya?"],
            "expected_keywords": ["satu", "tim", "konten", "isinya", "cuma", "agen", "gimana", "cara", "kerjanya"],
        },
        {
            "scene_id": "s02_jadwal",
            "node_focus": "jadwal",
            "camera": {"x": -210, "y": -540, "zoom": 1.28},
            "display_text": "Tiap 2 hari, jam 12 siang, jadwal otomatis membangunkan agen kode.",
            "tts_raw_text": "Tiap dua hari, jam dua belas siang, jadwal otomatis membangunkan agen kode.",
            "tts_phonetic_text": "Tiap dua hari, jam dua belas siang, jadwal otomatis membangunkan agen kode. ...",
            "highlight_words": ["2", "12", "otomatis", "agen", "kode."],
            "expected_keywords": ["tiap", "dua", "hari", "jam", "belas", "siang", "jadwal", "otomatis", "membangunkan", "agen", "kode"],
        },
        {
            "scene_id": "s03_riset",
            "node_focus": "riset",
            "camera": {"x": 270, "y": -440, "zoom": 1.32},
            "display_text": "Pertama, dia riset topik paling baru, cuma dari sumber yang valid.",
            "tts_raw_text": "Pertama, dia riset topik paling baru, cuma dari sumber yang valid.",
            "tts_phonetic_text": "Pertama, dia riset topik paling baru, cuma dari sumber yang valid. ...",
            "highlight_words": ["riset", "baru,", "valid."],
            "expected_keywords": ["pertama", "dia", "riset", "topik", "paling", "baru", "cuma", "dari", "sumber", "yang", "valid"],
        },
        {
            "scene_id": "s04_naskah_suara",
            "node_focus": "suara",
            "camera": {"x": 330, "y": 140, "zoom": 1.26},
            "display_text": "Terus dia nulis naskah, dan bikin suara pakai VoiceStudio.",
            "tts_raw_text": "Terus dia nulis naskah, dan bikin suara pakai VoiceStudio.",
            "tts_phonetic_text": "Terus dia nulis naskah, dan bikin suara pakai Vois Studio. ...",
            "highlight_words": ["naskah,", "suara", "VoiceStudio."],
            "expected_keywords": ["terus", "dia", "nulis", "naskah", "dan", "bikin", "suara", "pakai", "voice", "studio"],
        },
        {
            "scene_id": "s05_dengar_ulang",
            "node_focus": "dengar_ulang",
            "camera": {"x": 140, "y": 540, "zoom": 1.34},
            "display_text": "Nah, ini bagian paling gilanya. Dia dengerin ulang suaranya sendiri.",
            "tts_raw_text": "Nah, ini bagian paling gilanya. Dia dengerin ulang suaranya sendiri.",
            "tts_phonetic_text": "Nah, ini bagian paling gilanya. Dia dengerin ulang suaranya sendiri. ...",
            "highlight_words": ["gilanya.", "dengerin", "ulang"],
            "expected_keywords": ["nah", "ini", "bagian", "paling", "gilanya", "dia", "dengerin", "ulang", "suaranya", "sendiri"],
        },
        {
            "scene_id": "s06_retake",
            "node_focus": "dengar_ulang",
            "camera": {"x": 140, "y": 540, "zoom": 1.34},
            "display_text": "Ada kata A.I. yang salah ucap? Dia rekam ulang, cuma kalimat itu.",
            # Attempt 1 sengaja memakai akronim mentah "A.I." yang sering dibaca "ai" oleh TTS,
            # sehingga Whisper QA mendeteksinya dan memicu Auto-Retake 1 kalimat dengan ejaan fonetik!
            "tts_raw_text": "Ada kata A.I. yang salah ucap? Dia rekam ulang, cuma kalimat itu.",
            "tts_phonetic_text": "Ada kata E-I yang salah ucap? Dia rekam ulang, cuma kalimat itu. ...",
            "force_pronunciation_audit": "A.I.",
            "highlight_words": ["A.I.", "salah", "rekam", "ulang,", "kalimat"],
            "expected_keywords": ["ada", "kata", "yang", "salah", "ucap", "dia", "rekam", "ulang", "cuma", "kalimat", "itu"],
        },
        {
            "scene_id": "s07_animasi_cek_frame",
            "node_focus": "animasi",
            "camera": {"x": -220, "y": 420, "zoom": 1.28},
            "display_text": "Habis itu dia nyusun animasi, ngecek tiap frame biar nggak ada yang nabrak, lalu render.",
            "tts_raw_text": "Habis itu dia nyusun animasi, ngecek tiap frame biar nggak ada yang nabrak, lalu render.",
            "tts_phonetic_text": "Habis itu dia nyusun animasi, ngecek tiap frem biar nggak ada yang nabrak, lalu render. ...",
            "highlight_words": ["animasi,", "frame", "nabrak,", "render."],
            "expected_keywords": ["habis", "itu", "dia", "nyusun", "animasi", "ngecek", "tiap", "biar", "ada", "yang", "nabrak", "lalu", "render"],
        },
        {
            "scene_id": "s08_render_tayang",
            "node_focus": "siap_tayang",
            "camera": {"x": -280, "y": -180, "zoom": 1.25},
            "display_text": "Cover, caption, video, semua siap tayang.",
            "tts_raw_text": "Cover, caption, video, semua siap tayang.",
            "tts_phonetic_text": "Kaver, kepsyen, video, semua siap tayang. ...",
            "highlight_words": ["Cover,", "caption,", "video,", "siap", "tayang."],
            "expected_keywords": ["video", "semua", "siap", "tayang"],
        },
        {
            "scene_id": "s09_outro_constellation",
            "node_focus": "constellation",
            "camera": {"x": 0, "y": 40, "zoom": 0.84},
            "display_text": "Bedanya sama workflow biasa? Kamu nggak nyambungin kotak satu per satu. Agennya yang mikir langkah mana yang harus diulang.",
            "tts_raw_text": "Bedanya sama workflow biasa? Kamu nggak nyambungin kotak satu per satu. Agennya yang mikir, langkah mana yang harus diulang.",
            "tts_phonetic_text": "Bedanya sama work flow biasa? Kamu nggak nyambungin kotak satu per satu. Agennya yang mikir, langkah mana yang harus diulang. ...",
            "highlight_words": ["biasa?", "satu", "Agennya", "diulang."],
            "expected_keywords": ["bedanya", "sama", "biasa", "kamu", "kotak", "satu", "agennya", "yang", "mikir", "langkah", "mana", "harus", "diulang"],
        },
    ]


def write_script(research: dict[str, Any], output_dir: Path, episode_code: str = "ep02-p46") -> dict[str, Any]:
    """Generate `ep02-p46.txt`, `caption.txt`, and `script.json`."""
    output_dir.mkdir(parents=True, exist_ok=True)
    scenes = build_playbook46_scenes(research)

    # 1. Write human-readable script file (ep02-p46.txt)
    txt_lines = [s["display_text"] for s in scenes]
    txt_path = output_dir / f"{episode_code}.txt"
    txt_path.write_text("\n\n".join(txt_lines) + "\n", encoding="utf-8")

    # 2. Write social media caption (caption.txt)
    caption_text = (
        "satu tim konten, isinya cuma satu agen AI 🤖\n"
        "riset, naskah, suara (VoiceStudio lokal), animasi, cek frame, render, sampai siap tayang.\n\n"
        "jalan sendiri, termasuk dengerin ulang pakai Whisper & rekam ulang kalimat yang salah ucap.\n\n"
        "#aiagent #voicestudio #remotion #automation #agenticai #b2bplaybook"
    )
    (output_dir / "caption.txt").write_text(caption_text, encoding="utf-8")

    # 3. Write structured script.json
    script_payload = {
        "episode_code": episode_code,
        "series": research.get("series", "B2B Playbook"),
        "part_label": research.get("part_label", "PART 46 · AGENTIC A.I."),
        "title": research.get("title", "Satu Tim Konten, Isinya Cuma Satu Agen"),
        "cron_schedule": "0 12 2-30/2 * *",
        "cron_human": "tiap 2 hari · 12:00 WIB · otomatis",
        "voice_engine": "VoiceStudio Local (k2-fsa/OmniVoice)",
        "voice_profile": "jasthink_id",
        "asr_engine": "MLX Whisper (whisper-base-mlx · word timestamps)",
        "scenes": scenes,
        "caption": caption_text,
    }
    (output_dir / "script.json").write_text(
        json.dumps(script_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return script_payload


if __name__ == "__main__":
    import argparse
    from riset import run_research

    parser = argparse.ArgumentParser(description="Modul 2: Penulis Naskah")
    parser.add_argument("--out", default="episodes/ep02-p46", help="Episode output directory")
    args = parser.parse_args()

    out_dir = Path(args.out)
    research_data = run_research("playbook46", out_dir)
    script_data = write_script(research_data, out_dir)
    print(f"[NASKAH ✓] {len(script_data['scenes'])} adegan ditulis ke {out_dir / 'ep02-p46.txt'}")
