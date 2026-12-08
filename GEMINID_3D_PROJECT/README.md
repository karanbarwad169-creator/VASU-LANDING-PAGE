# GEMINID_3D_PROJECT — Geminid Meteor Shower 2026 (Instagram Reel, 1080×1920, 30 fps)

Real CGI built in Blender 5.3 (Cycles) entirely from Python. Every object is
editable polygon geometry, every texture is NASA imagery or a CC0
human-made photo-scan, and nothing is AI-generated. See
`Documentation/asset_sources.md`.

| Shot | Content | Units |
|---|---|---|
| S1_Earth | Earth from space: NASA SVS textures, separate cloud shell, Rayleigh/Mie scattering atmosphere, time-lapse rotation ending on India, orbit and push-in | 1 = 1000 km |
| S2_Stream | Camera rides the Geminid stream 1,700 km up: tumbling meteoroids, Sun on the limb, meteors burning up below | 1 = 1 km |
| S3_Entry | One meteoroid hits the atmosphere: blackbody ablation glow on the leading face, plasma sheath, ionised trail, volumetric smoke, spark particles, fly-by then chase cam with shake | 1 = 1 m |
| S4_Phaethon | 3200 Phaethon (~5–6 km), dolly zoom into a 360° orbit, debris-stream particles, 3D labels | 1 = 1 km |
| S5_NightSky | Shower over a landscape, real star field for 14 Dec 2026 22:40 IST at 21°N, meteors radiating from Gemini, fireball flash, 3D date title | 1 = 1 m |

Pipeline: `fetch_assets.py` → `build_project.py` → `qc_check.py` → `render.py` →
`generate_audio.py` → `assemble_video.py`. Commands are in
`Documentation/installation_notes.md`.

Script map (as requested): scene setup `scene_setup.py`, object creation
`objects.py`, materials `materials.py`, lighting `lighting.py`, camera
animation `camera_animation.py`, particle systems `particles.py`, rendering
`render.py`, video assembly `assemble_video.py`. Also: `common.py`,
`build_project.py`, `qc_check.py`, `fetch_assets.py`, `generate_audio.py`.
