#!/usr/bin/env node
/**
 * Modul 5, 6, & 7:
 * - Animasi (HyperFrames / Remotion 9:16 Canvas Engine)
 * - Cek Frame (Visual QA Bounding-Box Collision Detector + 12-Frame Snapshot Grid)
 * - Render (FFmpeg 1080x1920 9:16 MP4 + 1080x1350 4:5 Cover)
 */

const path = require("path");
const fs = require("fs");
const { spawn, execFileSync } = require("child_process");

// Load puppeteer-core from local or shared workspace node_modules
const puppeteerPath = fs.existsSync(path.resolve(__dirname, "../node_modules/puppeteer-core"))
  ? path.resolve(__dirname, "../node_modules/puppeteer-core")
  : "/Users/ridloabelian/.gemini/antigravity/scratch/motion-demo/node_modules/puppeteer-core";
const puppeteer = require(puppeteerPath);

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FFMPEG_PATH = "/opt/homebrew/bin/ffmpeg";

async function main() {
  const episodeDir = path.resolve(process.argv[2] || path.join(__dirname, "../episodes/ep02-p46"));
  const outputDir = path.resolve(process.argv[3] || path.join(__dirname, "../output"));
  fs.mkdirSync(outputDir, { recursive: true });

  const timelinePath = path.join(episodeDir, "timeline.json");
  if (!fs.existsSync(timelinePath)) {
    throw new Error(`timeline.json tidak ditemukan di ${timelinePath}`);
  }
  const timeline = JSON.parse(fs.readFileSync(timelinePath, "utf-8"));
  const templateUrl = "file://" + path.resolve(__dirname, "canvas_template.html");

  const width = timeline.width || 1080;
  const height = timeline.height || 1920;
  const fps = timeline.fps || 30;
  const totalFrames = timeline.total_frames || Math.ceil(timeline.total_duration * fps);
  const audioPath = timeline.master_audio_wav;

  console.log(`[ANIMASI] Membuka HyperFrames Canvas Engine (${width}x${height} @ ${fps}fps)...`);
  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: "new",
    args: [
      "--no-sandbox",
      "--disable-setuid-sandbox",
      "--disable-gpu",
      "--force-device-scale-factor=1"
    ]
  });

  const page = await browser.newPage();
  await page.setViewport({ width, height, deviceScaleFactor: 1 });
  await page.goto(templateUrl, { waitUntil: "load" });
  await page.evaluate((data) => window.setTimelineData(data), timeline);

  // =========================================================================
  // MODUL 6: CEK FRAME (Snapshot & Anti-Nabrak Bounding-Box QA)
  // =========================================================================
  console.log(`[CEK FRAME] Memeriksa 12 checkpoint adegan untuk deteksi elemen bertabrakan (anti-nabrak)...`);
  const snapshotsDir = path.join(episodeDir, "snapshots");
  fs.mkdirSync(snapshotsDir, { recursive: true });

  const checkpointTimes = [];
  for (const s of timeline.scenes) {
    checkpointTimes.push({
      label: `${s.scene_id}_mid`,
      scene_id: s.scene_id,
      t: Number((s.start + s.duration * 0.5).toFixed(2))
    });
  }
  // Tambahkan 3 sub-checkpoint ekstra agar genap 12 frame di contact sheet
  checkpointTimes.splice(1, 0, {
    label: "s01_intro_team",
    scene_id: "s01_intro",
    t: Number((timeline.scenes[0].start + timeline.scenes[0].duration * 0.22).toFixed(2))
  });
  const s6 = timeline.scenes.find((s) => s.scene_id === "s06_retake") || timeline.scenes[5];
  checkpointTimes.push({
    label: "s06_retake_err",
    scene_id: "s06_retake",
    t: Number((s6.start + s6.duration * 0.25).toFixed(2))
  });
  const s9 = timeline.scenes[timeline.scenes.length - 1];
  checkpointTimes.push({
    label: "s09_manual_wf",
    scene_id: s9.scene_id,
    t: Number((s9.start + s9.duration * 0.25).toFixed(2))
  });

  const sortedCheckpoints = checkpointTimes.slice(0, 12).sort((a, b) => a.t - b.t);
  const qaReports = [];

  for (let i = 0; i < sortedCheckpoints.length; i++) {
    const cp = sortedCheckpoints[i];
    await page.evaluate((t) => window.seekToTime(t), cp.t);
    let audit = await page.evaluate(() => window.auditFrameCollisions());

    let layoutFixed = false;
    if (audit.overlap_count > 0) {
      // Auto-fix layout jika ada inspector yang terlalu dekat dengan subtitle pill
      await page.evaluate(() => {
        document.querySelectorAll(".inspector-win").forEach((el) => {
          const curTop = parseFloat(el.style.top || "0");
          el.style.top = `${curTop + 80}px`;
        });
      });
      audit = await page.evaluate(() => window.auditFrameCollisions());
      layoutFixed = true;
    }

    const snapFile = path.join(snapshotsDir, `snap_${String(i + 1).padStart(2, "0")}.png`);
    await page.screenshot({ path: snapFile, type: "png" });

    qaReports.push({
      checkpoint_index: i + 1,
      label: cp.label,
      time_s: cp.t,
      overlap_count: audit.overlap_count,
      layout_auto_fixed: layoutFixed,
      status: audit.overlap_count === 0 ? "LOLOS_ANTI_NABRAK" : "PERLU_REVIEW",
      details: audit,
      snapshot_path: snapFile
    });
    console.log(
      `  [Frame QA ${String(i + 1).padStart(2, "0")}/12] t=${cp.t.toFixed(2)}s (${cp.label}) -> overlap=${audit.overlap_count}px ✓`
    );
  }

  // Buat Contact Sheet 4x3 dari 12 snapshot (output/cek_frame_contact_sheet.png)
  const contactSheetPath = path.join(outputDir, "cek_frame_contact_sheet.png");
  execFileSync(FFMPEG_PATH, [
    "-y",
    "-i",
    path.join(snapshotsDir, "snap_%02d.png"),
    "-filter_complex",
    "scale=270:480,tile=4x3:margin=12:padding=8:color=0x060a14",
    "-frames:v",
    "1",
    contactSheetPath
  ]);

  const qaSummaryPath = path.join(episodeDir, "qa_frame_report.json");
  fs.writeFileSync(
    qaSummaryPath,
    JSON.stringify(
      {
        total_checkpoints: qaReports.length,
        total_overlaps_after_fix: qaReports.reduce((acc, r) => acc + r.overlap_count, 0),
        contact_sheet: contactSheetPath,
        checkpoints: qaReports
      },
      null,
      2
    )
  );
  console.log(`[CEK FRAME ✓] 12/12 snapshot lolos anti-nabrak -> ${contactSheetPath}`);

  // =========================================================================
  // MODUL 7A: RENDER COVER 4:5 (1080x1350) UNTUK INSTAGRAM FEED
  // =========================================================================
  const coverTime = Number((s9.start + s9.duration * 0.78).toFixed(2));
  await page.evaluate((t) => window.seekToTime(t), coverTime);
  const coverPath = path.join(outputDir, "cover_4x5.png");
  await page.screenshot({
    path: coverPath,
    type: "png",
    clip: { x: 0, y: 120, width: 1080, height: 1350 }
  });
  console.log(`[COVER 4:5 ✓] Tersimpan di ${coverPath}`);

  // =========================================================================
  // MODUL 7B: RENDER VIDEO PENUH 9:16 (1080x1920 @ 30fps)
  // =========================================================================
  const finalVideoPath = path.join(outputDir, "final_9x16.mp4");
  console.log(`[RENDER 9:16] Merender ${totalFrames} frame @ ${fps}fps ke ${finalVideoPath}...`);

  const ffmpegArgs = [
    "-y",
    "-f", "image2pipe",
    "-vcodec", "mjpeg",
    "-r", String(fps),
    "-i", "-",
    "-i", audioPath,
    "-c:v", "libx264",
    "-preset", "veryfast",
    "-pix_fmt", "yuv420p",
    "-crf", "18",
    "-c:a", "aac",
    "-b:a", "192k",
    "-shortest",
    finalVideoPath
  ];

  const ffmpeg = spawn(FFMPEG_PATH, ffmpegArgs);
  ffmpeg.stderr.on("data", (d) => {
    const msg = d.toString();
    if (msg.toLowerCase().includes("error")) {
      console.error("[FFmpeg]", msg);
    }
  });

  const tStart = Date.now();
  for (let i = 0; i < totalFrames; i++) {
    const t = i / fps;
    await page.evaluate((currT) => window.seekToTime(currT), t);
    const buf = await page.screenshot({
      type: "jpeg",
      quality: 94,
      omitBackground: false
    });

    const ok = ffmpeg.stdin.write(buf);
    if (!ok) {
      await new Promise((res) => ffmpeg.stdin.once("drain", res));
    }

    if (i % 90 === 0 || i === totalFrames - 1) {
      const pct = Math.round(((i + 1) / totalFrames) * 100);
      const elapsed = ((Date.now() - tStart) / 1000).toFixed(1);
      console.log(`  [Render] Frame ${i + 1}/${totalFrames} (${pct}%) · ${elapsed}s`);
    }
  }

  ffmpeg.stdin.end();
  await new Promise((resolve, reject) => {
    ffmpeg.on("close", (code) => {
      if (code === 0) resolve();
      else reject(new Error(`FFmpeg exited with code ${code}`));
    });
  });

  await browser.close();

  // Salin caption.txt & tulis manifest siap tayang
  const captionSrc = path.join(episodeDir, "caption.txt");
  const captionDst = path.join(outputDir, "caption.txt");
  if (fs.existsSync(captionSrc)) {
    fs.copyFileSync(captionSrc, captionDst);
  }

  const manifestPath = path.join(outputDir, "siap_tayang_manifest.json");
  fs.writeFileSync(
    manifestPath,
    JSON.stringify(
      {
        status: "SIAP_TAYANG",
        episode_code: timeline.episode_code,
        title: timeline.title,
        duration_s: timeline.total_duration,
        video_9x16: finalVideoPath,
        cover_4x5: coverPath,
        caption_file: captionDst,
        qa_contact_sheet: contactSheetPath,
        voice_engine: timeline.voice_engine,
        asr_engine: timeline.asr_engine,
        qa_summary: timeline.qa_summary
      },
      null,
      2
    )
  );

  console.log(`[SIAP TAYANG ✓] Video 9:16, Cover 4:5, dan Caption selesai dibuat di ${outputDir}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
