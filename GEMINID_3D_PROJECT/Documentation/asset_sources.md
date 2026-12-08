# Asset sources & licences

Every visual in this project is either (a) real imagery from NASA or a
photo-scan by a named human photographer, or (b) geometry/shaders written by
hand in Blender Python in this repository. **No AI-generated images, video,
textures, 3D meshes, voices or music are used.**

## Downloaded assets

| File (Assets/Textures) | Source | Author / credit | Licence | Used for |
|---|---|---|---|---|
| `stars_nasa_svs_starmap_2020_8k.exr` | NASA SVS #4851 "Deep Star Maps 2020" — https://svs.gsfc.nasa.gov/4851 | NASA's Scientific Visualization Studio (built from the Hipparcos-2, Tycho-2 and Gaia DR2 star catalogues) | NASA media: not copyrighted, free to use with credit ([NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/)) | Star background in all scenes; S5 rotated to the real sky for 14 Dec 2026, 21°N |
| `References/NASA_SVS_original/flat_earth_Largest_still.0330.jpg` (8192×4096) | NASA SVS #3615 "Equirectangular Projected Earth for 'LARGEST'" — https://svs.gsfc.nasa.gov/3615 | NASA's Scientific Visualization Studio | NASA media, credit required | Source of `earth_color_8k.jpg` + `earth_clouds_alpha_8k.png` |
| `References/NASA_SVS_original/earth_noClouds.0330.tif` (2048×1024) | NASA SVS #3615 (same page) | NASA's Scientific Visualization Studio | NASA media, credit required | Cloud-free reference + `earth_ocean_mask_4k.png` |
| `dark_rock_{diff,rough,nor_gl}_2k.jpg`, `dark_rock_disp_2k.png` | Poly Haven "Dark Rock" — https://polyhaven.com/a/dark_rock | Amal Kumar (photography & processing) | CC0 | Meteoroids, 3200 Phaethon |
| `rock_face_{diff,rough,nor_gl}_2k.jpg`, `rock_face_disp_2k.png` | Poly Haven "Rock Face" — https://polyhaven.com/a/rock_face | Greg Zaal (photography), Dario Barresi (processing) | CC0 | S5 landscape |

Note on the Earth map: SVS #3615 is a real satellite-derived (Blue Marble
family) Earth image whose colours NASA SVS art-directed for a planetarium
film. The cloud and surface layers here were separated from it by image
arithmetic in `Scripts/fetch_assets.py`. No pixels were synthesised by a
generative model.

### Exact filenames (checked by `Scripts/qc_check.py`)
Poly Haven Dark Rock (Amal Kumar, CC0): dark_rock_diff_2k.jpg, dark_rock_rough_2k.jpg, dark_rock_nor_gl_2k.jpg, dark_rock_disp_2k.png
Poly Haven Rock Face (Greg Zaal / Dario Barresi, CC0): rock_face_diff_2k.jpg, rock_face_rough_2k.jpg, rock_face_nor_gl_2k.jpg, rock_face_disp_2k.png
NASA SVS: stars_nasa_svs_starmap_2020_8k.exr, flat_earth_Largest_still.0330.jpg, earth_noClouds.0330.tif

### Derived files (made by `Scripts/fetch_assets.py`)
- `earth_color_8k.jpg` — cloud-free surface (white cloud cover un-mixed; fully overcast areas filled from NASA's cloud-free map)
- `earth_clouds_alpha_8k.png` — cloud opacity used on a separate 3D cloud shell
- `earth_ocean_mask_4k.png` — land/ocean mask driving ocean glint and roughness

## Assets I tried and could not use
- NASA Earth Observatory / Visible Earth (`eoimages.gsfc.nasa.gov`): the server reset every connection from this machine, so the full-resolution Blue Marble NG / Black Marble city-lights maps were not used. Night-side city lights are therefore absent.
- `github.com/nasa/NASA-3D-Resources`: outside this session's GitHub access. No 3D model of 3200 Phaethon exists there anyway, because no spacecraft has imaged it yet. JAXA's DESTINY+ flyby is planned for later this decade.
- Blender's official download server was blocked by the network policy. The official Blender Foundation `bpy` 5.3.0 package from PyPI was used instead; it is the same Blender and Cycles code.

## Procedural (hand-written) content — this repository
| Item | Script |
|---|---|
| Earth sphere, cloud shell, scattering atmosphere (Rayleigh 1/λ⁴ + Mie volume) | `objects.py`, `materials.py` |
| Meteoroid rocks (fractal-noise + crater displacement of an icosphere, 10k–40k faces) | `objects.rock_mesh` |
| 3200 Phaethon (163,842-vertex mesh, 28 craters, equatorial ridge) | `objects.phaethon` |
| Meteor trails, plasma sheath, ablation smoke, sparks, debris stream | `objects.py`, `materials.py`, `particles.py` |
| Landscape | `objects.terrain` |
| 3D typography | `objects.text3d` (fonts: Inter, SIL Open Font Licence, system-installed) |
| Sound effects & ambient music | `generate_audio.py` (numpy DSP synthesis) |

## Scientific references (facts shown on screen / used in the build)
These are well-established values. Please double-check them against the cited sources before you publish.
- Geminid radiant ≈ RA 07h28m, Dec +32.5° (near Castor); entry speed ≈ 35 km/s; peak ZHR ≈ 120–150. Source: International Meteor Organization (IMO) Meteor Shower Calendar, https://www.imo.net/resources/calendar/
- 3200 Phaethon: diameter roughly 5–6 km (Arecibo radar 2017: ~6 km, Taylor et al. 2019, *Planet. Space Sci.*; stellar occultations suggest ~5.1–5.4 km); orbital period ≈ 1.43 yr; perihelion ≈ 0.14 AU; parent body of the Geminids. Sources: NASA/JPL Small-Body Database (https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3200) and NASA Science, "Geminids" (https://science.nasa.gov/solar-system/meteors-meteorites/geminids/).
- Meteor colours: the head is mostly white-yellow from metal lines; persistent trains glow green from the 557.7 nm atomic-oxygen line. These are general meteor-spectroscopy results.
- Phaethon's surface in S4 is a **representative procedural model** with radar-like proportions, not a measured shape model. The on-screen title should be read that way.
