# 🤖 Agentic Content Studio (`B2B Playbook Part 46` Engine)

Implementasi *end-to-end* arsitektur **"Satu Tim Konten, Isinya Cuma Satu Agen AI"** (terinspirasi dari alur kerja `@jasthink_` B2B Playbook Part 46) menggunakan **VoiceStudio Lokal** (`k2-fsa/OmniVoice`), **MLX Whisper** (*word-level timestamps* & *self-correction retake*), **HyperFrames / Remotion** (*9:16 2D camera constellation motion graphics*), **Cek Frame Anti-Nabrak** (*DOM bounding-box collision QA*), dan **FFmpeg**.

---

## 🖼️ Preview Visual QA Contact Sheet & Cover 4:5

| 12-Frame Visual QA (`cek_frame_contact_sheet.png`) | Cover Instagram 4:5 (`cover_4x5.png`) |
| :---: | :---: |
| ![12-Frame Contact Sheet](output/cek_frame_contact_sheet.png) | ![Cover 4:5](output/cover_4x5.png) |

---

## 🧠 Arsitektur Pipeline 8-Tahap Otonom

```mermaid
flowchart TD
    Cron["🕒 Jadwal Cron (0 12 2-30/2 * *)"] --> Orch["🤖 Master Orchestrator (orchestrator.py)"]
    Orch --> Riset["🌐 Modul 1: Riset Sumber Valid (riset.py)"]
    Riset --> Naskah["📄 Modul 2: Naskah & Scene Graph (naskah.py)"]
    Naskah --> Suara["🎙️ Modul 3: VoiceStudio Lokal (OmniVoice · jasthink_id)"]
    Suara --> Whisper["🎧 Modul 4: Dengar Ulang (MLX Whisper Word Timestamps)"]
    Whisper -->|"✗ Salah Ucap (mis. 'A.I.')"| Retake["↻ Auto-Retake 1 Kalimat (Fonetik 'E-I')"]
    Retake --> Whisper
    Whisper -->|"✓ Lolos QA"| Animasi["🎬 Modul 5: Animasi 9:16 (canvas_template.html & Remotion)"]
    Animasi --> CekFrame["⊞ Modul 6: Cek Frame Anti-Nabrak (12 Checkpoint Audit)"]
    CekFrame -->|"Overlap > 0px"| FixLayout["↻ Auto-Fix Layout & Depth-of-Field Isolation"]
    FixLayout --> CekFrame
    CekFrame -->|"0px Overlap"| Render["✺ Modul 7 & 8: Render FFmpeg 9:16 + Cover 4:5 + Siap Tayang"]
```

1. **Jadwal (`0 12 2-30/2 * *`)**: Membangunkan orkestrator tiap 2 hari jam 12:00 WIB.
2. **Riset (`pipeline/riset.py`)**: Mengambil dan memvalidasi sinyal topik terbaru dari sumber valid (`Reuters`, `Gartner`, `IDC`, `OJK`, `BPS`, `OpenAlex`).
3. **Naskah (`pipeline/naskah.py`)**: Menyusun naskah multi-adegan (`ep02-p46.txt`), memetakan koordinat kamera 2D `(x, y, zoom)`, serta menyiapkan kamus fonetik Bahasa Indonesia (`PHONETIC_DICTIONARY`).
4. **Suara (`pipeline/suara_dan_dengar_ulang.py`)**: Mensintesis narasi Bahasa Indonesia per kalimat menggunakan **VoiceStudio lokal** (`http://127.0.0.1:3900/v1/audio/speech` · voice profile `jasthink_id`).
5. **Dengar Ulang & Auto-Retake (`pipeline/suara_dan_dengar_ulang.py`)**: Mendengarkan ulang setiap file audio menggunakan **Whisper** (`mlx-community/whisper-base-mlx` dengan `word_timestamps=True`). Jika ada akronim/kata yang salah ucap (mis. `A.I.`), agen **merekam ulang hanya kalimat tersebut** dengan normalisasi fonetik.
6. **Animasi (`engine/canvas_template.html` & `remotion/`)**: Menyusun kanvas konstelasi 2D dengan kamera *pan/zoom* halus, *karaoke subtitle pill* sinkron per kata, serta jendela inspeksi macOS.
7. **Cek Frame Anti-Nabrak (`engine/render_video.js`)**: Mengambil 12 *snapshot* adegan, mengaudit *bounding box* DOM agar tidak ada elemen yang bertabrakan (`overlap = 0px`), dan menghasilkan `output/cek_frame_contact_sheet.png`.
8. **Render & Siap Tayang (`engine/render_video.js` & `pipeline/siap_tayang.py`)**: Merender video vertikal `output/final_9x16.mp4` (1080×1920 @ 30fps), cover `output/cover_4x5.png` (1080×1350), dan `output/caption.txt`, siap di-*publish* via Instagram Graph API.

---

## 🚀 Cara Menjalankan

### Prasyarat
- **VoiceStudio** berjalan secara lokal di `http://127.0.0.1:3900` dengan engine `k2-fsa/OmniVoice` & `mlx-whisper`
- **Node.js 20+**, **Python 3.11+**, **FFmpeg**, dan **Google Chrome**

### Menjalankan Pipeline Penuh
```bash
npm install

# Jalankan seluruh pipeline dari Riset -> Naskah -> VoiceStudio -> Whisper Retake -> Cek Frame -> Render MP4
npm run pipeline

# Hanya render ulang video & visual QA dari timeline.json yang sudah ada
npm run render

# Cetak baris jadwal cron otomatis (tiap 2 hari jam 12:00 siang)
npm run cron
```
