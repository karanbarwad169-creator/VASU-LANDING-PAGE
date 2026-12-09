"""Assemble the Instagram Reel (1080x1920, 30 fps, H.264 + AAC) with FFmpeg.

Timeline:
  [facecam HOOK] -> S1 Earth -> S2 Stream -> S3 Entry -> S4 Phaethon -> S5 Night sky -> [facecam CTA]

  python assemble_video.py --frames Preview_Renders --src-fps 15 \
      --hook Assets/Footage/hook.mp4 --cta Assets/Footage/cta.mp4 \
      --voiceover Assets/Audio/voiceover.wav --subtitles Assets/Audio/voiceover.srt \
      --out Final_Renders/Geminids_2026_Reel.mp4

Without --hook/--cta it builds the 3D B-roll only (for preview review).
Your facecam and voice are used as-is: no AI face/voice processing. The
facecam keeps its own audio unless --voiceover is supplied.
Subtitles are clipped to the 3D section so they never cover your face.
"""
import argparse
import json
import os
import re
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCENES = ["S1_Earth", "S2_Stream", "S3_Entry", "S4_Phaethon", "S5_NightSky"]
# transition INTO each segment (xfade names) and its length (s)
TRANSITIONS = ["fadewhite", "smoothup", "fadewhite", "circleopen", "fade", "fadeblack"]
XF = 0.4
W, H, FPS = 1080, 1920, 30


def run(cmd):
    print("+", " ".join(cmd[:6]), "...")
    subprocess.run(cmd, check=True)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)["format"]["duration"])


def has_audio(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                          "stream=index", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return bool(out.strip())


def scene_clip(frames_dir, scene, src_fps, tmp):
    out = os.path.join(tmp, f"{scene}.mp4")
    run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(src_fps), "-pattern_type", "glob",
         "-i", os.path.join(frames_dir, scene, f"{scene}_*.png"),
         "-vf", f"scale={W}:{H}:flags=lanczos,fps={FPS},format=yuv420p",
         "-c:v", "libx264", "-crf", "14", "-preset", "medium", out])
    return out


def facecam_clip(src, tmp, name, start=0.0, dur=None):
    """Scale/crop the real footage to fill 9:16 - nothing else touches it."""
    out = os.path.join(tmp, f"{name}.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-ss", str(start)]
    if dur:
        cmd += ["-t", str(dur)]
    cmd += ["-i", src, "-vf",
            f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},format=yuv420p",
            "-an", "-c:v", "libx264", "-crf", "14", out]
    run(cmd)
    return out


def clip_srt(srt_in, srt_out, t0, t1):
    """Keep only cues inside the 3D section [t0, t1] (no captions on face)."""
    def ts(s):
        h, m, rest = s.split(":")
        sec, ms = rest.split(",")
        return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000

    def fmt(x):
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

    blocks = re.split(r"\n\s*\n", open(srt_in, encoding="utf-8").read().strip())
    out, n = [], 0
    for b in blocks:
        lines = b.strip().splitlines()
        if len(lines) < 3:
            continue
        a, c = [ts(x.strip()) for x in lines[1].split("-->")]
        a, c = max(a, t0), min(c, t1)
        if c - a < 0.2:
            continue
        n += 1
        out.append(f"{n}\n{fmt(a)} --> {fmt(c)}\n" + "\n".join(lines[2:]))
    open(srt_out, "w", encoding="utf-8").write("\n\n".join(out) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default=os.path.join(ROOT, "Final_Renders"))
    ap.add_argument("--src-fps", type=float, default=30)
    ap.add_argument("--hook")
    ap.add_argument("--hook-start", type=float, default=0.0)
    ap.add_argument("--hook-dur", type=float, default=None)
    ap.add_argument("--cta")
    ap.add_argument("--cta-start", type=float, default=0.0)
    ap.add_argument("--cta-dur", type=float, default=None)
    ap.add_argument("--voiceover")
    ap.add_argument("--subtitles")
    ap.add_argument("--music", default=os.path.join(ROOT, "Assets", "Audio", "music_ambient.wav"))
    ap.add_argument("--music-db", type=float, default=-5)
    ap.add_argument("--out", default=os.path.join(ROOT, "Final_Renders", "Geminids_2026_Reel.mp4"))
    a = ap.parse_args()

    tmp = tempfile.mkdtemp(prefix="reel_")
    segs, kinds = [], []
    if a.hook:
        segs.append(facecam_clip(a.hook, tmp, "hook", a.hook_start, a.hook_dur))
        kinds.append("face")
    for s in SCENES:
        if os.path.isdir(os.path.join(a.frames, s)):
            segs.append(scene_clip(a.frames, s, a.src_fps, tmp))
            kinds.append(s)
    if a.cta:
        segs.append(facecam_clip(a.cta, tmp, "cta", a.cta_start, a.cta_dur))
        kinds.append("face")

    durs = [duration(p) for p in segs]
    # xfade chain
    inputs, filt = [], []
    for p in segs:
        inputs += ["-i", p]
    starts = [0.0]
    last = "[0:v]"
    t = durs[0]
    for i in range(1, len(segs)):
        tr = TRANSITIONS[min(i - 1 + (0 if a.hook else 1), len(TRANSITIONS) - 1)]
        off = t - XF
        filt.append(f"{last}[{i}:v]xfade=transition={tr}:duration={XF}:offset={off:.3f}[v{i}]")
        last = f"[v{i}]"
        starts.append(off)
        t = off + durs[i]
    total = t
    vlabel = last
    broll0 = starts[kinds.index("S1_Earth")] if "S1_Earth" in kinds else 0
    broll1 = (starts[kinds.index("S5_NightSky")] + durs[kinds.index("S5_NightSky")]) if "S5_NightSky" in kinds else total
    if a.subtitles:
        srt = os.path.join(tmp, "broll.srt")
        clip_srt(a.subtitles, srt, broll0 + 0.2, broll1 - 0.2)
        style = ("FontName=Inter,FontSize=13,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H80000000,"
                 "BorderStyle=1,Outline=1.2,Shadow=0,MarginV=70,Alignment=2")
        filt.append(f"{vlabel}subtitles='{srt}':force_style='{style}'[vs]")
        vlabel = "[vs]"

    # ---- audio: voice (or facecam sound) + ducked music + SFX on transitions
    n = len(segs)
    ain, alabels = [], []
    idx = n
    if a.voiceover:
        ain += ["-i", a.voiceover]
        alabels.append((idx, "voice"))
        idx += 1
    elif a.hook or a.cta:
        # keep the original facecam audio, placed at its segments
        for src, k, st, dd in ((a.hook, "hook", a.hook_start, a.hook_dur), (a.cta, "cta", a.cta_start, a.cta_dur)):
            if src and has_audio(src):
                ain += ["-ss", str(st)] + (["-t", str(dd)] if dd else []) + ["-i", src]
                alabels.append((idx, k))
                idx += 1
    ain += ["-i", a.music]
    music_i = idx
    idx += 1
    sfx = {}
    for name in ("sfx_whoosh.wav", "sfx_meteor_flyby.wav", "sfx_impact.wav"):
        ain += ["-i", os.path.join(ROOT, "Assets", "Audio", name)]
        sfx[name] = idx
        idx += 1

    af, mix = [], []
    for i, k in alabels:
        if k == "voice":
            af.append(f"[{i}:a]aresample=48000,asplit=2[voice][vkey]")
            mix.append("[voice]")
        else:
            delay = 0 if k == "hook" else int(starts[-1] * 1000)
            af.append(f"[{i}:a]aresample=48000,adelay={delay}|{delay}[{k}]")
            mix.append(f"[{k}]")
    af.append(f"[{music_i}:a]atrim=0:{total:.3f},volume={a.music_db}dB,afade=t=out:st={total - 2:.3f}:d=2[mus]")
    if a.voiceover:
        af.append("[mus][vkey]sidechaincompress=threshold=0.1:ratio=2:attack=30:release=500[musd]")
        mix.append("[musd]")
    else:
        mix.append("[mus]")
    # SFX cues: whoosh on every transition, fly-by in S2/S3, impact on title
    cues = [("sfx_whoosh.wav", s - 0.6) for s in starts[1:]]
    if "S2_Stream" in kinds:
        cues.append(("sfx_meteor_flyby.wav", starts[kinds.index("S2_Stream")] + 1.0))
    if "S3_Entry" in kinds:
        cues.append(("sfx_meteor_flyby.wav", starts[kinds.index("S3_Entry")] + 1.6))
    if "S5_NightSky" in kinds:
        cues.append(("sfx_impact.wav", starts[kinds.index("S5_NightSky")] + 2.0))
    for j, (name, at) in enumerate(cues):
        ms = max(0, int(at * 1000))
        vol = {"sfx_whoosh.wav": -24, "sfx_meteor_flyby.wav": -18}.get(name, -8)
        af.append(f"[{sfx[name]}:a]volume={vol}dB,adelay={ms}|{ms}[s{j}]")
        mix.append(f"[s{j}]")
    af.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=longest,"
              f"atrim=0:{total:.3f},alimiter=limit=0.9,loudnorm=I=-14:TP=-1.5:LRA=11[aout]")

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    cmd = (["ffmpeg", "-y", "-loglevel", "error"] + inputs + ain +
           ["-filter_complex", ";".join(filt + af) if filt else ";".join(af),
            "-map", vlabel if filt else "0:v", "-map", "[aout]",
            "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-crf", "16",
            "-preset", "slow", "-r", str(FPS), "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
            "-movflags", "+faststart", a.out])
    run(cmd)
    print(f"wrote {a.out}  ({total:.2f}s)")


if __name__ == "__main__":
    main()
