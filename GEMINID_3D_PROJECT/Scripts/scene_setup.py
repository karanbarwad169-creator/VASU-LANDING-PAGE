"""Scene setup: Cycles render settings, colour management, NASA star-map world
and a light-touch compositor (physically based bloom + vignette).
"""
import bpy

from common import load_image

QUALITY = {
    # name: (samples, resolution %, adaptive threshold)
    "draft": (16, 50, 0.1),
    "preview": (48, 50, 0.05),
    "final": (256, 100, 0.01),
}


def configure_render(sc, quality="preview", motion_blur=True, volumes=False):
    samples, pct, thr = QUALITY[quality]
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    # GPU is used automatically when present; this machine is CPU-only.
    prefs = bpy.context.preferences.addons["cycles"].preferences
    gpu = None
    for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            if any(d.type != "CPU" for d in prefs.devices):
                gpu = backend
                break
        except TypeError:
            continue
    if gpu:
        for d in prefs.devices:
            d.use = True
        cy.device = "GPU"
    else:
        prefs.compute_device_type = "NONE"
        cy.device = "CPU"

    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = thr
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    # Global illumination: full path tracing with sensible bounce limits.
    cy.max_bounces = 8
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 3
    cy.transmission_bounces = 6
    cy.volume_bounces = 1 if volumes else 0
    cy.transparent_max_bounces = 16
    cy.sample_clamp_indirect = 8.0
    cy.volume_step_rate = 1.0 if quality == "final" else 2.0
    cy.use_light_tree = True
    sc.render.film_transparent = False
    sc.render.resolution_percentage = pct
    sc.render.use_motion_blur = motion_blur
    sc.render.motion_blur_shutter = 0.5  # 180-degree shutter, like a film camera
    sc.render.use_persistent_data = True

    # Colour management: AgX filmic tone mapping, slightly punchy contrast.
    sc.display_settings.display_device = "sRGB"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0

    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"


def star_world(sc, strength=1.0, rotation=(0, 0, 0), name="World_Stars"):
    """World background = NASA SVS Deep Star Maps 2020 (real Gaia/Hipparcos
    based all-sky map, equirectangular, linear HDR)."""
    w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = rotation
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = load_image("stars_nasa_svs_starmap_2020_8k.exr", "Linear Rec.709")
    env.interpolation = "Cubic"
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    # Light paths: stars are seen by the camera but contribute ~nothing to lighting
    lp = nt.nodes.new("ShaderNodeLightPath")
    black = nt.nodes.new("ShaderNodeBackground")
    black.inputs["Color"].default_value = (0, 0, 0, 1)
    mix = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    L = nt.links
    L.new(tc.outputs["Generated"], mp.inputs["Vector"])
    L.new(mp.outputs["Vector"], env.inputs["Vector"])
    L.new(env.outputs["Color"], bg.inputs["Color"])
    L.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    L.new(black.outputs["Background"], mix.inputs[1])
    L.new(bg.outputs["Background"], mix.inputs[2])
    L.new(mix.outputs["Shader"], out.inputs["Surface"])
    sc.world = w
    return w


def compositor(sc, bloom=0.6, threshold=1.0, size=7, vignette=0.25):
    """Bloom from the real HDR highlights (Glare node) + gentle lens vignette."""
    ng = bpy.data.node_groups.new(f"Comp_{sc.name}", "CompositorNodeTree")
    sc.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    N = ng.nodes
    rl = N.new("CompositorNodeRLayers")
    rl.scene = sc
    out = N.new("NodeGroupOutput")
    glare = N.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Quality"].default_value = "High"
    glare.inputs["Threshold"].default_value = threshold
    glare.inputs["Strength"].default_value = bloom
    glare.inputs["Size"].default_value = size / 10.0 if size > 1 else size
    L = ng.links
    L.new(rl.outputs["Image"], glare.inputs["Image"])
    last = glare.outputs["Image"]
    if vignette > 0:
        ell = N.new("CompositorNodeEllipseMask")
        ell.inputs["Size"].default_value = (0.95, 0.95)
        blur = N.new("CompositorNodeBlur")
        blur.inputs["Size"].default_value = (300, 300)
        L.new(ell.outputs["Mask"], blur.inputs["Image"])
        mix = N.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = vignette
        L.new(last, mix.inputs["A"])
        L.new(blur.outputs["Image"], mix.inputs["B"])
        last = mix.outputs["Result"]
    L.new(last, out.inputs[0])
    return ng
