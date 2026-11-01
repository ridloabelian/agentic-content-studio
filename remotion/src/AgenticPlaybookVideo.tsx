import React from "react";
import { AbsoluteFill, Audio, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface WordItem {
  word: string;
  start: number;
  end: number;
  highlight?: boolean;
}

export interface PhraseItem {
  phrase_id: string;
  start: number;
  end: number;
  words: WordItem[];
}

export interface SceneItem {
  scene_id: string;
  node_focus: string;
  camera: { x: number; y: number; zoom: number };
  display_text: string;
  start: number;
  end: number;
  duration: number;
  subtitle_phrases: PhraseItem[];
}

export interface TimelinePayload {
  series: string;
  part_label: string;
  total_duration: number;
  master_audio_wav: string;
  scenes: SceneItem[];
  waveform_30fps: number[];
}

const NODES: Record<string, { x: number; y: number; title: string; sub: string; color: string; icon: string }> = {
  orchestrator: { x: 0, y: 0, title: "Claude Code", sub: "agen · orkestrator", color: "#f97316", icon: ">_" },
  jadwal: { x: -220, y: -580, title: "Jadwal", sub: "cron · tiap 2 hari 12:00", color: "#f59e0b", icon: "🕒" },
  riset: { x: 310, y: -470, title: "Riset", sub: "WebSearch · sumber valid", color: "#0ea5e9", icon: "🌐" },
  naskah: { x: 450, y: -70, title: "Naskah", sub: "Write · naskah V0", color: "#818cf8", icon: "📄" },
  suara: { x: 370, y: 280, title: "Suara", sub: "VoiceStudio · OmniVoice", color: "#ec4899", icon: "🎙️" },
  dengar_ulang: { x: 140, y: 620, title: "Dengar ulang", sub: "Whisper · cek ucapan", color: "#10b981", icon: "🎧" },
  animasi: { x: -230, y: 540, title: "Animasi", sub: "HyperFrames · Remotion", color: "#38bdf8", icon: "🎬" },
  cek_frame: { x: -420, y: 210, title: "Cek frame", sub: "snapshot · anti nabrak", color: "#f59e0b", icon: "⊞" },
  render: { x: -410, y: -150, title: "Render", sub: "FFmpeg · 9:16 + 4:5", color: "#a855f7", icon: "✺" },
  siap_tayang: { x: -250, y: -380, title: "Siap tayang", sub: "auto-post · Instagram API", color: "#22c55e", icon: "✈️" },
};

export const AgenticPlaybookVideo: React.FC<{ timeline: TimelinePayload }> = ({ timeline }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;

  let activeIdx = 0;
  for (let i = 0; i < timeline.scenes.length; i++) {
    if (t >= timeline.scenes[i].start) {
      activeIdx = i;
    }
  }
  const scene = timeline.scenes[activeIdx];
  const prevScene = activeIdx > 0 ? timeline.scenes[activeIdx - 1] : scene;
  const localFrames = Math.max(0, Math.round((t - scene.start) * fps));

  const camProgress = spring({
    frame: localFrames,
    fps,
    config: { damping: 18, stiffness: 90, mass: 0.9 },
  });

  const camX = interpolate(camProgress, [0, 1], [prevScene.camera.x, scene.camera.x]);
  const camY = interpolate(camProgress, [0, 1], [prevScene.camera.y, scene.camera.y]);
  const camZoom = interpolate(camProgress, [0, 1], [prevScene.camera.zoom, scene.camera.zoom]);

  const activePhrase =
    scene.subtitle_phrases.filter((p) => t >= p.start - 0.08).slice(-1)[0] || scene.subtitle_phrases[0];

  return (
    <AbsoluteFill style={{ backgroundColor: "#04060c", color: "#f8fafc", fontFamily: "Inter, sans-serif" }}>
      {/* Header */}
      <div
        style={{
          position: "absolute",
          top: 136,
          left: 68,
          right: 68,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          zIndex: 40,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
          <div
            style={{
              width: 44,
              height: 44,
              borderRadius: 10,
              background: "#fff",
              color: "#04060c",
              fontWeight: 900,
              fontSize: 28,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            J
          </div>
          <span style={{ fontSize: 29, fontWeight: 700 }}>{timeline.series}</span>
        </div>
        <span style={{ fontFamily: "JetBrains Mono, monospace", fontSize: 21, letterSpacing: "0.16em", color: "#cbd5e1" }}>
          {timeline.part_label}
        </span>
      </div>

      {/* Karaoke Subtitle Pill */}
      <div
        style={{
          position: "absolute",
          top: 238,
          left: 54,
          right: 54,
          display: "flex",
          justifyContent: "center",
          zIndex: 45,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            flexWrap: "wrap",
            justifyContent: "center",
            gap: "14px 16px",
            padding: "24px 42px",
            borderRadius: 26,
            background: "rgba(11, 16, 30, 0.88)",
            border: "1.5px solid rgba(255,255,255,0.18)",
          }}
        >
          {activePhrase?.words.map((w, idx) => {
            const spoken = t >= w.start - 0.04;
            return (
              <span
                key={idx}
                style={{
                  fontSize: 50,
                  fontWeight: 800,
                  color: spoken ? (w.highlight ? "#38bdf8" : "#ffffff") : "rgba(248,250,252,0.26)",
                }}
              >
                {w.word}
              </span>
            );
          })}
        </div>
      </div>

      {/* 2D Infinite Canvas */}
      <div
        style={{
          position: "absolute",
          left: 540,
          top: 1030,
          transform: `scale(${camZoom}) translate3d(${-camX}px, ${-camY}px, 0)`,
          transformOrigin: "0 0",
        }}
      >
        {Object.entries(NODES).map(([id, n]) => (
          <div
            key={id}
            style={{
              position: "absolute",
              left: n.x,
              top: n.y,
              transform: "translate3d(-50%, -50%, 0)",
              display: "flex",
              alignItems: "center",
              gap: 20,
              padding: "22px 32px",
              borderRadius: 26,
              background: "rgba(12, 18, 32, 0.95)",
              border: `2px solid ${n.color}`,
              boxShadow: `0 0 38px ${n.color}44`,
              whiteSpace: "nowrap",
            }}
          >
            <div
              style={{
                width: 68,
                height: 68,
                borderRadius: 18,
                background: `${n.color}33`,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontSize: 32,
              }}
            >
              {n.icon}
            </div>
            <div>
              <div style={{ fontSize: 36, fontWeight: 800 }}>{n.title}</div>
              <div style={{ fontSize: 19, color: n.color, fontFamily: "JetBrains Mono, monospace" }}>{n.sub}</div>
            </div>
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};
