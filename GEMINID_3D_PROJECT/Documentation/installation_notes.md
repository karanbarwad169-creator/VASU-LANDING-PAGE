# Installation notes

## Where this was built
Claude ran this in a **cloud Linux container**, not on your own computer.
No computer of yours was connected to the session, so your own hardware was
never inspected and nothing was installed on it.

| Item | Container |
|---|---|
| OS | Ubuntu 24.04.5 LTS, x86-64 |
| CPU | Intel Xeon @ 2.30 GHz, 4 vCPU |
| GPU | **none**, so Cycles rendered on the CPU |
| RAM | 15 GB |
| Free disk | ~61 GB |
| Python | 3.13.18 |
| Git | 2.43.0 |
| FFmpeg | 6.1.1 (pre-installed) |
| Blender | not installed. Used `bpy` 5.3.0 (official Blender Foundation build of Blender 5.3 as a Python module, includes Cycles) |

What was installed, and why:
1. `python3 -m venv bvenv && bvenv/bin/pip install bpy==5.3.0 numpy`: Blender + Cycles. `download.blender.org` was blocked by the container's network policy, so the official PyPI package was used.
2. `apt-get install libegl1 libgl1 libxkbcommon0 libsm6 libxi6 libxxf86vm1 libxfixes3 libxrender1`: runtime libraries Blender needs for rendering. Without them the render crashed.
3. No other software was installed.

## Running it on your own computer (recommended for the final render)
1. Install **Blender 4.2 LTS or newer** (5.x recommended) from https://www.blender.org/download/. Admin rights are only needed for a system-wide install; the portable zip/tar needs none.
2. Install FFmpeg (https://ffmpeg.org/download.html) and Python 3.11+ with `pip install numpy pillow`.
3. Get the assets: `python Scripts/fetch_assets.py`. It downloads the NASA star map, which is larger than GitHub's 100 MB file limit and so isn't committed.
4. Build the .blend: `blender -b -P Scripts/build_project.py -- final`
5. Check it: `blender -b -P Scripts/qc_check.py`
6. Render: `blender -b -P Scripts/render.py -- final all`
7. Audio: `python Scripts/generate_audio.py`
8. Assemble (see below).

GPU: `scene_setup.configure_render` automatically uses OptiX, CUDA, HIP, Metal or oneAPI when present. On an RTX-class GPU the final render is typically 10–40× faster than this 4-core CPU.

## Render settings by quality
| quality | samples | resolution | adaptive threshold | use |
|---|---|---|---|---|
| draft | 16 | 540×960 | 0.1 | layout and motion review (the delivered preview) |
| preview | 48 | 540×960 | 0.05 | look development |
| final | 256 | 1080×1920 | 0.01 | delivery |

All qualities use Cycles path tracing (GI with 8 bounces), OpenImageDenoise,
a 180° shutter for motion blur, AgX view transform with the Medium High
Contrast look, physically based bloom, and depth of field where set per
camera.

Measured CPU times on this container at draft quality are about 6–20 s per
frame. Final quality is estimated at 2–6 min per frame, so roughly 25–75
hours for 750 frames on this CPU. That is why the final render needs a GPU
machine, or a lower sample count.

## Assembling the reel
```
python Scripts/assemble_video.py --frames Final_Renders --src-fps 30 \
  --hook Assets/Footage/hook.mp4 --cta Assets/Footage/cta.mp4 \
  --voiceover Assets/Audio/voiceover.wav --subtitles Assets/Audio/voiceover.srt
```
- Your facecam is only scaled and cropped to 9:16. Your voice is only levelled (loudness normalised to −14 LUFS for Instagram). Nothing is AI-processed.
- Music ducks automatically under your voice (sidechain compression).
- Subtitles are clipped to the 3D section, so captions never sit over your face.
- Whooshes land on every transition, fly-by sounds play in S2 and S3, and an impact hits under the date title.

## Blender 5.x API notes (for anyone editing the scripts)
- Geometry Nodes modifier inputs are set via `mod.properties.inputs.<Socket_N>.value`, no longer `mod["Socket_N"]`.
- The compositor is a node group assigned to `scene.compositing_node_group`.
- When rendering several scenes from one file, set `bpy.context.window.scene` first, or animation isn't evaluated.
- Cycles depth of field ignores `unit_settings.scale_length`, so `camera_animation.camera(unit_m=…)` scales the f-stop for km-scale scenes.
- Legacy particle systems don't simulate in a headless `bpy` render, which is why `particles.py` uses stateless Geometry Nodes particles.
