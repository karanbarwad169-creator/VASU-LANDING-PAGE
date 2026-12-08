"""Download the verified source assets and derive the Earth layers.

Sources (see Documentation/asset_sources.md for licences):
  NASA SVS 4851  Deep Star Maps 2020 (8k EXR)
  NASA SVS 3615  Equirectangular Earth (8k, with clouds) + cloud-free 2k
  Poly Haven     dark_rock, rock_face (CC0 photo-scanned PBR, 2k)

Then splits the NASA image into a cloud-free colour map, a cloud alpha map
and an ocean mask (pure image arithmetic, documented below).
Needs: requests-free (urllib), numpy, pillow.
"""
import os
import urllib.request

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX = os.path.join(ROOT, "Assets", "Textures")
REF = os.path.join(ROOT, "Assets", "References", "NASA_SVS_original")

FILES = {
    os.path.join(TEX, "stars_nasa_svs_starmap_2020_8k.exr"):
        "https://svs.gsfc.nasa.gov/vis/a000000/a004800/a004851/starmap_2020_8k.exr",
    os.path.join(REF, "flat_earth_Largest_still.0330.jpg"):
        "https://svs.gsfc.nasa.gov/vis/a000000/a003600/a003615/flat_earth_Largest_still.0330.jpg",
    os.path.join(REF, "earth_noClouds.0330.tif"):
        "https://svs.gsfc.nasa.gov/vis/a000000/a003600/a003615/earth_noClouds.0330.tif",
}
for tset in ("dark_rock", "rock_face"):
    for m in ("diff", "rough", "nor_gl"):
        FILES[os.path.join(TEX, f"{tset}_{m}_2k.jpg")] = \
            f"https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/{tset}/{tset}_{m}_2k.jpg"
    FILES[os.path.join(TEX, f"{tset}_disp_2k.png")] = \
        f"https://dl.polyhaven.org/file/ph-assets/Textures/png/2k/{tset}/{tset}_disp_2k.png"


def download():
    for path, url in FILES.items():
        if os.path.exists(path):
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        print("downloading", url)
        urllib.request.urlretrieve(url, path)


def derive_earth():
    Image.MAX_IMAGE_PIXELS = None
    c = np.asarray(Image.open(os.path.join(REF, "flat_earth_Largest_still.0330.jpg")).convert("RGB"),
                   np.float32) / 255
    nc = np.asarray(Image.open(os.path.join(REF, "earth_noClouds.0330.tif")).convert("RGB")
                    .resize((8192, 4096), Image.BICUBIC), np.float32) / 255
    Lc, Ln = c.mean(2), nc.mean(2)
    sat = c.max(2) - c.min(2)
    # clouds = brightening relative to the cloud-free map, low saturation
    a = np.clip((Lc - Ln) / np.maximum(1 - Ln, 0.08), 0, 1) * np.clip(1 - (sat - 0.12) / 0.25, 0, 1)
    a = np.clip((a - 0.04) / 0.85, 0, 1) ** 0.9
    w = np.clip(a, 0, 0.92)[..., None]
    surf = np.clip((c - w) / (1 - w), 0, 1)  # un-mix white cloud cover
    blend = np.clip((a - 0.5) / 0.4, 0, 1)[..., None]
    surf = surf * (1 - blend) + nc * blend  # fully overcast -> cloud-free NASA map
    Image.fromarray((surf * 255).astype(np.uint8)).save(os.path.join(TEX, "earth_color_8k.jpg"), quality=95)
    Image.fromarray((a * 255).astype(np.uint8)).save(os.path.join(TEX, "earth_clouds_alpha_8k.png"))
    oc = ((nc[..., 2] > nc[..., 0] + 0.05) & (Ln < 0.5)).astype(np.float32)
    Image.fromarray((oc * 255).astype(np.uint8)).resize((4096, 2048)).save(
        os.path.join(TEX, "earth_ocean_mask_4k.png"))


if __name__ == "__main__":
    download()
    derive_earth()
    print("assets ready")
