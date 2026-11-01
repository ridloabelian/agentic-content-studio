#!/usr/bin/env python3
"""
AGENTIC CONTENT STUDIO · MASTER ORCHESTRATOR
============================================
Implementasi end-to-end arsitektur "Satu Tim Konten, Isinya Cuma Satu Agen AI"
(@jasthink_ B2B Playbook Part 46) menggunakan VoiceStudio Lokal + Whisper +
HyperFrames/Remotion + FFmpeg:

1. JADWAL      : Cron `0 12 2-30/2 * *` (Tiap 2 hari, jam 12:00 WIB)
2. RISET       : Validasi topik tech & AI terbaru dari sumber valid (Reuters, Gartner, IDC, OJK, BPS)
3. NASKAH      : Penyusunan naskah `epXX-pXX.txt`, kamus fonetik, & scene graph kamera 2D
4. SUARA       : Sintesis suara lokal via VoiceStudio (`http://127.0.0.1:3900`, `k2-fsa/OmniVoice`)
5. DENGAR ULANG: Audit ucapan via Whisper (`mlx-whisper` word-timestamps) & Auto-Retake 1 kalimat
6. ANIMASI     : Penyusunan timeline motion graphics 9:16 (node constellation + karaoke subtitle)
7. CEK FRAME   : Inspeksi 12 snapshot untuk memastikan 0px elemen bertabrakan (anti-nabrak)
8. RENDER      : FFmpeg 9:16 MP4 + Cover 4:5 PNG + Caption + Siap Tayang (Instagram Graph API)
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from naskah import write_script
from riset import run_research
from siap_tayang import publish_to_instagram_reels
from suara_dan_dengar_ulang import run_voice_and_qa_pipeline


def run_full_pipeline(topic: str, episode_code: str, root_dir: Path) -> dict:
    episode_dir = root_dir / "episodes" / episode_code
    output_dir = root_dir / "output"
    assets_dir = root_dir / "assets"

    print("=" * 72)
    print(f"🤖 AGENTIC CONTENT STUDIO · EPISODE {episode_code.upper()}")
    print("=" * 72)

    # 1. Riset
    print("\n[1/6] 🌐 RISET TOPIK TERBARU (Sumber Valid)...")
    research = run_research(topic=topic, output_dir=episode_dir)
    print(f"      ✓ Topik: {research['title']} ({len(research['verified_sources'])} sumber terverifikasi)")

    # 2. Naskah
    print("\n[2/6] 📄 MENULIS NASKAH & SCENE GRAPH...")
    script = write_script(research=research, output_dir=episode_dir, episode_code=episode_code)
    print(f"      ✓ Naskah tersimpan di: {episode_dir / f'{episode_code}.txt'}")

    # 3 & 4. Suara (VoiceStudio Local) + Dengar Ulang (Whisper QA & Auto-Retake)
    print("\n[3/6] 🎙️ SINTESIS SUARA (VoiceStudio Lokal) & 🎧 DENGAR ULANG (Whisper QA)...")
    timeline = run_voice_and_qa_pipeline(
        script_data=script,
        output_dir=episode_dir,
        assets_dir=assets_dir,
    )
    print(
        f"      ✓ QA Selesai: {timeline['qa_summary']['passed_sentences']}/{timeline['qa_summary']['total_sentences']} kalimat lolos "
        f"({timeline['qa_summary']['retaken_sentences']} kalimat di-retake otomatis)"
    )

    # 5 & 6. Animasi + Cek Frame Anti-Nabrak + Render 9:16 & Cover 4:5
    print("\n[4/6] 🎬 ANIMASI, ⊞ CEK FRAME ANTI-NABRAK, & ✺ RENDER VIDEO 9:16 + COVER 4:5...")
    render_script = root_dir / "engine" / "render_video.js"
    subprocess.run(
        ["node", str(render_script), str(episode_dir), str(output_dir)],
        check=True,
    )

    # 7. Siap Tayang
    print("\n[5/6] ✈️ SIAP TAYANG (Staging & Instagram API Check)...")
    manifest_path = output_dir / "siap_tayang_manifest.json"
    publish_result = publish_to_instagram_reels(manifest_path)
    print(f"      ✓ Status Publikasi: {publish_result['mode']}")

    print("\n[6/6] ✅ PIPELINE SELESAI!")
    print(f"      • Video 9:16       : {output_dir / 'final_9x16.mp4'}")
    print(f"      • Cover 4:5        : {output_dir / 'cover_4x5.png'}")
    print(f"      • QA Contact Sheet : {output_dir / 'cek_frame_contact_sheet.png'}")
    print(f"      • Caption          : {output_dir / 'caption.txt'}")
    print("=" * 72)
    return publish_result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Master Orchestrator Agentic Content Studio")
    parser.add_argument("--topic", default="playbook46", help="Topik riset atau 'playbook46'")
    parser.add_argument("--episode", default="ep02-p46", help="Kode episode")
    parser.add_argument(
        "--print-cron",
        action="store_true",
        help="Tampilkan konfigurasi cron jadwal otomatis tiap 2 hari jam 12:00 siang",
    )
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent.parent
    if args.print_cron:
        cron_line = (
            f"0 12 2-30/2 * * cd {project_root} && "
            f"/opt/homebrew/bin/python3 {project_root / 'pipeline/orchestrator.py'} >> {project_root / 'output/cron.log'} 2>&1"
        )
        print(cron_line)
        sys.exit(0)

    run_full_pipeline(topic=args.topic, episode_code=args.episode, root_dir=project_root)
