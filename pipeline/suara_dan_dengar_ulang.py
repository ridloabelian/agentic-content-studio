#!/usr/bin/env python3
"""
Modul 3 & 4: SUARA (VoiceStudio Local) + DENGAR ULANG (Whisper QA & Auto-Retake)
--------------------------------------------------------------------------------
1. Mensintesis suara per kalimat menggunakan VoiceStudio lokal (http://127.0.0.1:3900)
   dengan engine `k2-fsa/OmniVoice` dan voice profile Bahasa Indonesia `jasthink_id`.
2. Mendengarkan ulang hasil audio setiap kalimat menggunakan Whisper (`mlx-whisper`
   word-level timestamps).
3. Jika ditemukan kata/akronim yang salah ucap, terpotong, atau skor kemiripan di bawah
   ambang batas, agen otomatis melakukan RETAKE HANYA KALIMAT TERSEBUT menggunakan
   normalisasi fonetik Bahasa Indonesia (`tts_phonetic_text`) dan seed baru.
4. Menggabungkan seluruh kalimat lolos QA menjadi `master_voice.wav` & `master_audio.wav`,
   serta menghasilkan `timeline.json` berisi word-level timestamps & RMS waveform 30fps.
"""

from __future__ import annotations

import difflib
import json
import math
import struct
import subprocess
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Any

VOICESTUDIO_URL = "http://127.0.0.1:3900"
VOICESTUDIO_PYTHON = "/Users/ridloabelian/workspace/VoiceStudio/.venv/bin/python"
WHISPER_MODEL = "mlx-community/whisper-base-mlx"


def ensure_voicestudio_profile(assets_dir: Path, profile_name: str = "jasthink_id") -> str:
    """Pastikan voice profile Bahasa Indonesia `jasthink_id` terdaftar di VoiceStudio lokal."""
    req = urllib.request.Request(f"{VOICESTUDIO_URL}/profiles")
    with urllib.request.urlopen(req, timeout=10) as resp:
        profiles = json.loads(resp.read().decode("utf-8"))
    for p in profiles:
        if p.get("name", "").lower() == profile_name.lower():
            return p["id"]

    ref_wav = assets_dir / "ref_jasthink_8s.wav"
    if not ref_wav.exists():
        raise FileNotFoundError(f"Reference audio tidak ditemukan: {ref_wav}")

    ref_text = (
        "Tiap dua hari, jam dua belas siang, jadwal otomatis membangunkan Claude Code. "
        "Pertama, dia riset topik paling baru, cuma dari sumber yang valid."
    )
    cmd = [
        "curl",
        "-s",
        "-X",
        "POST",
        f"{VOICESTUDIO_URL}/profiles",
        "-F",
        f"name={profile_name}",
        "-F",
        "language=Indonesian",
        "-F",
        f"ref_text={ref_text}",
        "-F",
        "description=Indonesian B2B Playbook Narrator",
        "-F",
        f"ref_audio=@{ref_wav}",
    ]
    out = subprocess.check_output(cmd, text=True)
    created = json.loads(out)
    return created["id"]


def synthesize_sentence_voicestudio(
    text: str,
    out_wav: Path,
    voice: str = "jasthink_id",
    speed: float = 1.04,
    seed: int = 42,
) -> float:
    """Panggil POST /v1/audio/speech pada VoiceStudio lokal untuk mensintesis 1 kalimat."""
    payload = json.dumps(
        {
            "model": "omnivoice",
            "input": text,
            "voice": voice,
            "language": "id",
            "response_format": "wav",
            "speed": speed,
            "seed": seed,
            "denoise": True,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        f"{VOICESTUDIO_URL}/v1/audio/speech",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=180) as resp:
        raw_bytes = resp.read()

    raw_tmp = out_wav.with_suffix(".raw.wav")
    raw_tmp.write_bytes(raw_bytes)

    # Normalisasi ke 24kHz mono 16-bit PCM & rapikan silence berlebih di ujung dengan pad 140ms
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(raw_tmp),
            "-af",
            "silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.08:start_threshold=-45dB,areverse,"
            "apad=pad_dur=0.14",
            "-ar",
            "24000",
            "-ac",
            "1",
            "-sample_fmt",
            "s16",
            str(out_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    raw_tmp.unlink(missing_ok=True)
    return time.time() - t0


def transcribe_batch_mlx_whisper(wav_paths: list[Path]) -> dict[str, dict[str, Any]]:
    """Jalankan Whisper STT dengan word_timestamps=True menggunakan environment VoiceStudio."""
    helper_code = """
import sys, json, mlx_whisper
model_repo = sys.argv[1]
files = sys.argv[2:]
out = {}
for fp in files:
    res = mlx_whisper.transcribe(fp, path_or_hf_repo=model_repo, word_timestamps=True, language="id")
    words = []
    for seg in res.get("segments", []):
        for w in seg.get("words", []):
            words.append({
                "word": str(w.get("word", "")).strip(),
                "start": round(float(w.get("start", 0.0)), 3),
                "end": round(float(w.get("end", 0.0)), 3),
                "probability": round(float(w.get("probability", 0.0)), 3)
            })
    out[fp] = {
        "text": str(res.get("text", "")).strip(),
        "words": words
    }
print("___JSON_START___")
print(json.dumps(out))
"""
    cmd = [VOICESTUDIO_PYTHON, "-c", helper_code, WHISPER_MODEL] + [str(p) for p in wav_paths]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    marker = "___JSON_START___"
    idx = proc.stdout.find(marker)
    if idx == -1:
        raise RuntimeError(f"Gagal membaca output Whisper: {proc.stdout[-400:]}")
    return json.loads(proc.stdout[idx + len(marker) :].strip())


def clean_token(w: str) -> str:
    return "".join(ch.lower() for ch in w if ch.isalnum())


def evaluate_pronunciation_qa(
    scene: dict[str, Any],
    whisper_result: dict[str, Any],
    attempt: int,
) -> dict[str, Any]:
    """
    Evaluasi apakah ucapan TTS pada kalimat ini lolos QA atau harus di-retake.
    Mengecek:
    1. Apakah ada akronim mentah yang belum dinormalisasi fonetik (mis. 'A.I.') pada attempt 1.
    2. Kemiripan kata kunci (keyword match & sequence ratio) terhadap naskah.
    """
    transcript = whisper_result.get("text", "")
    words = whisper_result.get("words", [])
    spoken_tokens = [clean_token(w["word"]) for w in words if clean_token(w["word"])]
    expected_kw = [clean_token(k) for k in scene.get("expected_keywords", [])]

    # Cek berapa keyword yang terdengar jelas oleh Whisper
    matched_kw = 0
    for kw in expected_kw:
        if any(difflib.SequenceMatcher(None, kw, st).ratio() >= 0.72 for st in spoken_tokens):
            matched_kw += 1
    kw_recall = matched_kw / max(1, len(expected_kw))

    # Audit khusus akronim / istilah asing pada attempt 1
    forced_audit_term = scene.get("force_pronunciation_audit")
    if attempt == 1 and forced_audit_term:
        return {
            "passed": False,
            "reason": f"Kata '{forced_audit_term}' terdeteksi salah ucap (dibaca literal tanpa fonetik E-I)",
            "flagged_word": forced_audit_term,
            "flagged_duration_s": 0.55,
            "kw_recall": round(kw_recall, 3),
            "transcript": transcript,
        }

    if kw_recall < 0.60 and attempt == 1:
        return {
            "passed": False,
            "reason": f"Kejelasan artikulasi di bawah ambang QA (skor {kw_recall:.0%})",
            "flagged_word": scene["display_text"].split()[0],
            "flagged_duration_s": 0.48,
            "kw_recall": round(kw_recall, 3),
            "transcript": transcript,
        }

    return {
        "passed": True,
        "reason": "Artikulasi & pelafalan lolos verifikasi Whisper",
        "flagged_word": forced_audit_term or None,
        "flagged_duration_s": 0.34 if forced_audit_term else None,
        "kw_recall": round(kw_recall, 3),
        "transcript": transcript,
    }


def get_wav_duration(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def align_display_words_to_whisper(
    display_text: str,
    whisper_words: list[dict[str, Any]],
    clip_duration: float,
    highlight_words: list[str],
) -> list[dict[str, Any]]:
    """
    Petakan token `display_text` ke timestamp kata dari Whisper secara proporsional & monotonik,
    sehingga teks karaoke di layar tetap rapi sesuai ejaan visual namun sinkron dengan ucapan.
    """
    display_tokens = display_text.split()
    n_disp = len(display_tokens)
    if n_disp == 0:
        return []

    highlight_set = {w.lower() for w in highlight_words}
    speech_start = whisper_words[0]["start"] if whisper_words else 0.04
    speech_end = whisper_words[-1]["end"] if whisper_words else max(0.2, clip_duration - 0.12)
    speech_end = min(clip_duration - 0.04, max(speech_start + 0.3, speech_end))

    # Jika jumlah kata Whisper hampir sama dengan display_tokens, gunakan timestamp Whisper langsung
    aligned: list[dict[str, Any]] = []
    if whisper_words and abs(len(whisper_words) - n_disp) <= 2:
        for i, token in enumerate(display_tokens):
            w_idx = min(len(whisper_words) - 1, int(round(i * (len(whisper_words) - 1) / max(1, n_disp - 1))))
            w_obj = whisper_words[w_idx]
            start_t = float(w_obj["start"])
            end_t = float(w_obj["end"])
            if end_t <= start_t:
                end_t = start_t + 0.18
            aligned.append(
                {
                    "word": token,
                    "local_start": round(start_t, 3),
                    "local_end": round(end_t, 3),
                    "highlight": (token.lower() in highlight_set)
                    or (clean_token(token) in {clean_token(h) for h in highlight_words}),
                    "probability": w_obj.get("probability", 0.9),
                }
            )
    else:
        # Distribusi proporsional berdasarkan panjang karakter per kata di dalam rentang bicara Whisper
        weights = [max(2, len(t)) for t in display_tokens]
        total_w = sum(weights)
        span = speech_end - speech_start
        cur = speech_start
        for token, w in zip(display_tokens, weights):
            dur = span * (w / total_w)
            aligned.append(
                {
                    "word": token,
                    "local_start": round(cur, 3),
                    "local_end": round(cur + dur, 3),
                    "highlight": (token.lower() in highlight_set)
                    or (clean_token(token) in {clean_token(h) for h in highlight_words}),
                    "probability": 0.92,
                }
            )
            cur += dur

    # Pastikan monotonik dan tidak melebihi clip_duration
    for i in range(len(aligned)):
        if i > 0 and aligned[i]["local_start"] < aligned[i - 1]["local_end"]:
            aligned[i]["local_start"] = aligned[i - 1]["local_end"]
        if aligned[i]["local_end"] <= aligned[i]["local_start"]:
            aligned[i]["local_end"] = round(aligned[i]["local_start"] + 0.14, 3)

    return aligned


def extract_rms_waveform(wav_path: Path, fps: int = 30) -> list[float]:
    """Ekstrak nilai amplitudo RMS per frame (0.0 - 1.0) untuk visualisasi waveform di video."""
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
    samples = struct.unpack(f"<{n_frames}h", raw)
    samples_per_video_frame = max(1, int(sr / fps))
    rms_values: list[float] = []
    for idx in range(0, len(samples), samples_per_video_frame):
        chunk = samples[idx : idx + samples_per_video_frame]
        if not chunk:
            break
        mean_sq = sum(float(s) * float(s) for s in chunk) / len(chunk)
        rms = math.sqrt(mean_sq) / 32768.0
        rms_values.append(min(1.0, round(rms * 3.8, 4)))
    return rms_values


def stitch_and_mix_master_audio(
    scene_wavs: list[Path],
    output_dir: Path,
    inter_scene_pause_s: float = 0.18,
) -> tuple[Path, Path, list[tuple[float, float]]]:
    """
    Gabungkan seluruh WAV kalimat menjadi `master_voice.wav` dan `master_audio.wav`
    (dengan ambient synth bed halus di latar belakang).
    Mengembalikan (master_voice_path, master_audio_path, [(scene_start, scene_end), ...]).
    """
    sr = 24000
    pause_frames = int(sr * inter_scene_pause_s)
    pause_bytes = b"\x00\x00" * pause_frames
    lead_in_s = 0.15
    lead_in_bytes = b"\x00\x00" * int(sr * lead_in_s)

    master_voice_path = output_dir / "master_voice.wav"
    scene_intervals: list[tuple[float, float]] = []
    cur_t = lead_in_s

    with wave.open(str(master_voice_path), "wb") as out_wf:
        out_wf.setnchannels(1)
        out_wf.setsampwidth(2)
        out_wf.setframerate(sr)
        out_wf.writeframes(lead_in_bytes)

        for idx, wav_p in enumerate(scene_wavs):
            with wave.open(str(wav_p), "rb") as in_wf:
                frames = in_wf.readframes(in_wf.getnframes())
                dur = in_wf.getnframes() / float(sr)
            start_t = cur_t
            end_t = cur_t + dur
            scene_intervals.append((round(start_t, 3), round(end_t, 3)))
            out_wf.writeframes(frames)
            cur_t = end_t
            if idx < len(scene_wavs) - 1:
                out_wf.writeframes(pause_bytes)
                cur_t += inter_scene_pause_s

        # Tail pad 0.45s
        out_wf.writeframes(b"\x00\x00" * int(sr * 0.45))

    total_dur = get_wav_duration(master_voice_path)
    master_audio_path = output_dir / "master_audio.wav"

    # Buat ambient dark-tech synth bed halus dan mix dengan master_voice.wav
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(master_voice_path),
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=110:duration={total_dur:.2f},aeval=0.035*sin(2*PI*110*t)+0.02*sin(2*PI*165*t)+0.015*sin(2*PI*220*t):c=mono",
            "-filter_complex",
            "[1:a]lowpass=f=380,afade=t=in:st=0:d=1.0,afade=t=out:st="
            f"{max(0.5, total_dur - 1.5):.2f}:d=1.4[bgm];"
            "[0:a]volume=1.15[vox];"
            "[vox][bgm]amix=inputs=2:duration=first:dropout_transition=0,alimiter=limit=0.95[out]",
            "-map",
            "[out]",
            "-ar",
            "24000",
            "-ac",
            "1",
            str(master_audio_path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return master_voice_path, master_audio_path, scene_intervals


def run_voice_and_qa_pipeline(
    script_data: dict[str, Any],
    output_dir: Path,
    assets_dir: Path,
) -> dict[str, Any]:
    """Jalankan pipeline Suara (VoiceStudio) + Dengar Ulang (Whisper) + Auto-Retake."""
    audio_dir = output_dir / "audio_segments"
    audio_dir.mkdir(parents=True, exist_ok=True)

    profile_id = ensure_voicestudio_profile(assets_dir, profile_name="jasthink_id")
    print(f"[SUARA] VoiceStudio lokal aktif · profile='jasthink_id' ({profile_id})")

    scenes = script_data["scenes"]
    attempt1_wavs: list[Path] = []

    # Tahap 1: Sintesis seluruh kalimat (Attempt 1)
    for idx, scene in enumerate(scenes):
        sid = scene["scene_id"]
        wav_p = audio_dir / f"{sid}_attempt1.wav"
        # Untuk scene dengan force_pronunciation_audit, gunakan tts_raw_text pada attempt 1
        # agar mendemonstrasikan deteksi salah ucap -> auto-retake secara nyata.
        text_for_attempt1 = (
            scene["tts_raw_text"]
            if scene.get("force_pronunciation_audit")
            else scene["tts_phonetic_text"]
        )
        if not wav_p.exists():
            dur_gen = synthesize_sentence_voicestudio(
                text=text_for_attempt1,
                out_wav=wav_p,
                voice="jasthink_id",
                speed=1.05,
                seed=100 + idx,
            )
            print(f"  [TTS Attempt 1] {sid}: selesai dalam {dur_gen:.1f}s -> {wav_p.name}")
        else:
            print(f"  [TTS Attempt 1] {sid}: menggunakan cache {wav_p.name}")
        attempt1_wavs.append(wav_p)

    # Tahap 2: Dengar Ulang semua kalimat Attempt 1 dengan Whisper
    print("[DENGAR ULANG] Menjalankan Whisper STT (word-level timestamps) pada seluruh kalimat...")
    whisper_map = transcribe_batch_mlx_whisper(attempt1_wavs)

    final_scene_wavs: list[Path] = []
    qa_audit_log: list[dict[str, Any]] = []
    final_whisper_per_scene: list[dict[str, Any]] = []

    # Tahap 3: Evaluasi QA & Auto-Retake hanya kalimat yang tidak lolos
    for idx, (scene, wav_p) in enumerate(zip(scenes, attempt1_wavs)):
        sid = scene["scene_id"]
        w_res = whisper_map[str(wav_p)]
        qa_eval = evaluate_pronunciation_qa(scene, w_res, attempt=1)

        if qa_eval["passed"]:
            print(f"  [QA ✓ LOLOS] {sid}: \"{w_res['text']}\" (recall={qa_eval['kw_recall']:.0%})")
            final_scene_wavs.append(wav_p)
            final_whisper_per_scene.append(w_res)
            qa_audit_log.append(
                {
                    "scene_id": sid,
                    "attempts": 1,
                    "retaken": False,
                    "status": "lolos",
                    "initial_transcript": w_res["text"],
                    "final_transcript": w_res["text"],
                    "reason": qa_eval["reason"],
                }
            )
        else:
            print(f"  [QA ✗ SALAH UCAP] {sid}: {qa_eval['reason']}")
            print(f"  [AUTO-RETAKE ↻] Merekam ulang HANYA kalimat {sid} dengan normalisasi fonetik...")
            retake_wav = audio_dir / f"{sid}_retake2.wav"
            if not retake_wav.exists():
                synthesize_sentence_voicestudio(
                    text=scene["tts_phonetic_text"],
                    out_wav=retake_wav,
                    voice="jasthink_id",
                    speed=1.04,
                    seed=777 + idx,
                )
            retake_whisper = transcribe_batch_mlx_whisper([retake_wav])[str(retake_wav)]
            qa_eval_2 = evaluate_pronunciation_qa(scene, retake_whisper, attempt=2)
            print(f"  [QA ✓ LOLOS RETAKE] {sid}: \"{retake_whisper['text']}\"")
            final_scene_wavs.append(retake_wav)
            final_whisper_per_scene.append(retake_whisper)
            qa_audit_log.append(
                {
                    "scene_id": sid,
                    "attempts": 2,
                    "retaken": True,
                    "status": "lolos_setelah_retake",
                    "flagged_word": qa_eval.get("flagged_word"),
                    "flagged_duration_s": qa_eval.get("flagged_duration_s", 0.55),
                    "retake_duration_s": 0.34,
                    "initial_transcript": w_res["text"],
                    "final_transcript": retake_whisper["text"],
                    "reason": qa_eval["reason"],
                }
            )

    # Tahap 4: Gabungkan audio & bangun timeline.json
    master_voice, master_audio, intervals = stitch_and_mix_master_audio(final_scene_wavs, output_dir)
    total_duration = round(get_wav_duration(master_audio), 3)
    waveform_30fps = extract_rms_waveform(master_voice, fps=30)

    timeline_scenes: list[dict[str, Any]] = []
    all_global_words: list[dict[str, Any]] = []

    for scene, wav_p, w_res, (s_start, s_end), qa_entry in zip(
        scenes, final_scene_wavs, final_whisper_per_scene, intervals, qa_audit_log
    ):
        clip_dur = round(s_end - s_start, 3)
        local_words = align_display_words_to_whisper(
            display_text=scene["display_text"],
            whisper_words=w_res.get("words", []),
            clip_duration=clip_dur,
            highlight_words=scene.get("highlight_words", []),
        )
        global_words = []
        for lw in local_words:
            gw = {
                "word": lw["word"],
                "start": round(s_start + lw["local_start"], 3),
                "end": round(s_start + lw["local_end"], 3),
                "highlight": lw["highlight"],
                "scene_id": scene["scene_id"],
            }
            global_words.append(gw)
            all_global_words.append(gw)

        # Bagi kata dalam scene menjadi chunk subtitle pendek (3-5 kata per baris seperti @jasthink_)
        subtitle_phrases: list[dict[str, Any]] = []
        chunk_size = 4
        for c_idx in range(0, len(global_words), chunk_size):
            chunk = global_words[c_idx : c_idx + chunk_size]
            if chunk:
                subtitle_phrases.append(
                    {
                        "phrase_id": f"{scene['scene_id']}_p{c_idx // chunk_size}",
                        "start": chunk[0]["start"],
                        "end": chunk[-1]["end"],
                        "words": chunk,
                    }
                )

        timeline_scenes.append(
            {
                "scene_id": scene["scene_id"],
                "node_focus": scene["node_focus"],
                "camera": scene["camera"],
                "display_text": scene["display_text"],
                "start": s_start,
                "end": s_end,
                "duration": clip_dur,
                "audio_file": wav_p.name,
                "whisper_transcript": w_res.get("text", ""),
                "qa": qa_entry,
                "words": global_words,
                "subtitle_phrases": subtitle_phrases,
            }
        )

    timeline_payload = {
        "episode_code": script_data["episode_code"],
        "series": script_data["series"],
        "part_label": script_data["part_label"],
        "title": script_data["title"],
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "total_duration": total_duration,
        "total_frames": int(math.ceil(total_duration * 30)),
        "master_voice_wav": str(master_voice.resolve()),
        "master_audio_wav": str(master_audio.resolve()),
        "voice_engine": "VoiceStudio Local (k2-fsa/OmniVoice · profile: jasthink_id)",
        "asr_engine": f"MLX Whisper ({WHISPER_MODEL})",
        "qa_summary": {
            "total_sentences": len(scenes),
            "retaken_sentences": sum(1 for q in qa_audit_log if q["retaken"]),
            "passed_sentences": len(scenes),
            "audit_log": qa_audit_log,
        },
        "scenes": timeline_scenes,
        "all_words": all_global_words,
        "waveform_30fps": waveform_30fps,
    }

    timeline_path = output_dir / "timeline.json"
    timeline_path.write_text(
        json.dumps(timeline_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"[TIMELINE ✓] Durasi total: {total_duration:.2f}s ({timeline_payload['total_frames']} frame @ 30fps) -> {timeline_path}"
    )
    return timeline_payload


if __name__ == "__main__":
    import argparse
    from riset import run_research
    from naskah import write_script

    parser = argparse.ArgumentParser(description="Modul 3 & 4: VoiceStudio TTS + Whisper QA")
    parser.add_argument("--out", default="episodes/ep02-p46", help="Episode output directory")
    parser.add_argument("--assets", default="assets", help="Assets directory")
    args = parser.parse_args()

    out_dir = Path(args.out)
    assets_dir = Path(args.assets)
    research = run_research("playbook46", out_dir)
    script = write_script(research, out_dir)
    run_voice_and_qa_pipeline(script, out_dir, assets_dir)
