"""Deterministic offline unit and smoke tests for Agentic Content Studio pipeline modules."""

from __future__ import annotations

import json
import math
import struct
import subprocess
import sys
import wave
from pathlib import Path

from naskah import apply_phonetic_normalization, build_playbook46_scenes, write_script
from riset import TRUSTED_SOURCES, run_research
from siap_tayang import publish_to_instagram_reels
from suara_dan_dengar_ulang import (
    align_display_words_to_whisper,
    clean_token,
    evaluate_pronunciation_qa,
    extract_rms_waveform,
    get_wav_duration,
)


def _write_synthetic_wav(path: Path, sr: int = 24000, duration_s: float = 0.5) -> None:
    n_samples = int(sr * duration_s)
    frames = bytearray()
    for i in range(n_samples):
        val = int(12000 * math.sin(2.0 * math.pi * 440.0 * (i / sr)))
        frames.extend(struct.pack("<h", val))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(frames))


def test_riset_and_naskah_end_to_end(tmp_path: Path) -> None:
    research = run_research("playbook46", output_dir=tmp_path)
    assert research["topic_id"] == "playbook46"
    assert len(research["verified_sources"]) == 5
    assert research["trusted_registry"] == TRUSTED_SOURCES
    assert (tmp_path / "research.json").is_file()

    script = write_script(research, output_dir=tmp_path, episode_code="ep99-test")
    assert len(script["scenes"]) == 9
    assert (tmp_path / "ep99-test.txt").is_file()
    assert (tmp_path / "caption.txt").is_file()
    assert (tmp_path / "script.json").is_file()

    scenes = build_playbook46_scenes(research)
    assert scenes[5]["force_pronunciation_audit"] == "A.I."


def test_phonetic_normalization_and_token_cleaning() -> None:
    norm = apply_phonetic_normalization("Pakai VoiceStudio dan Whisper untuk B2B AI")
    assert "Vois Studio" in norm
    assert "Wisper" in norm
    assert "Bi Tu Bi" in norm
    assert "E-I" in norm
    assert norm.endswith("...")
    assert clean_token("A.I.!") == "ai"


def test_pronunciation_qa_auto_retake_and_alignment() -> None:
    scene = {
        "display_text": "Ada kata A.I. yang salah ucap?",
        "force_pronunciation_audit": "A.I.",
        "expected_keywords": ["ada", "kata", "yang", "salah", "ucap"],
    }
    whisper_ok = {
        "text": "Ada kata AI yang salah ucap",
        "words": [
            {"word": "Ada", "start": 0.10, "end": 0.25, "probability": 0.95},
            {"word": "kata", "start": 0.26, "end": 0.45, "probability": 0.95},
            {"word": "AI", "start": 0.46, "end": 0.70, "probability": 0.92},
            {"word": "yang", "start": 0.71, "end": 0.85, "probability": 0.96},
            {"word": "salah", "start": 0.86, "end": 1.05, "probability": 0.94},
            {"word": "ucap", "start": 1.06, "end": 1.30, "probability": 0.93},
        ],
    }

    fail_attempt = evaluate_pronunciation_qa(scene, whisper_ok, attempt=1)
    assert fail_attempt["passed"] is False
    assert fail_attempt["flagged_word"] == "A.I."

    pass_attempt = evaluate_pronunciation_qa(scene, whisper_ok, attempt=2)
    assert pass_attempt["passed"] is True
    assert pass_attempt["kw_recall"] == 1.0

    aligned = align_display_words_to_whisper(
        scene["display_text"],
        whisper_ok["words"],
        clip_duration=1.6,
        highlight_words=["A.I."],
    )
    assert len(aligned) == 6
    assert aligned[2]["highlight"] is True
    for idx in range(1, len(aligned)):
        assert aligned[idx]["local_start"] >= aligned[idx - 1]["local_end"]


def test_wav_duration_rms_waveform_and_staging_manifest(tmp_path: Path, monkeypatch) -> None:
    wav_path = tmp_path / "tone.wav"
    _write_synthetic_wav(wav_path, sr=24000, duration_s=0.5)
    assert abs(get_wav_duration(wav_path) - 0.5) < 1e-3

    rms = extract_rms_waveform(wav_path, fps=30)
    assert len(rms) == 15
    assert all(0.0 <= v <= 1.0 for v in rms)
    assert max(rms) > 0.1

    monkeypatch.delenv("IG_USER_ID", raising=False)
    monkeypatch.delenv("IG_ACCESS_TOKEN", raising=False)
    cap = tmp_path / "caption.txt"
    cap.write_text("Test caption #aiagent", encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "caption_file": str(cap),
                "video_9x16": str(tmp_path / "final_9x16.mp4"),
                "cover_4x5": str(tmp_path / "cover_4x5.png"),
            }
        ),
        encoding="utf-8",
    )
    res = publish_to_instagram_reels(manifest)
    assert res["mode"] == "STAGED_LOCAL_READY"
    assert res["ready_to_publish"] is True


def test_orchestrator_print_cron_cli() -> None:
    root = Path(__file__).resolve().parents[1]
    proc = subprocess.run(
        [sys.executable, str(root / "pipeline" / "orchestrator.py"), "--print-cron"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "0 12 2-30/2 * *" in proc.stdout
    assert "orchestrator.py" in proc.stdout
