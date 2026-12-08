"""Physically based materials for every object in the reel.

All colour data comes from real imagery (NASA SVS Earth maps, Poly Haven CC0
photo-scanned rock). Nothing here is AI-generated: these are hand-written
Cycles node trees.
"""
import bpy

from common import load_image


def _nodes(name):
    # never delete an existing material: other scenes may already use it
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    return m, nt.nodes, nt.links


def _out(N, L, surface=None, volume=None, displacement=None):
    o = N.new("ShaderNodeOutputMaterial")
    o.target = "CYCLES"
    if surface is not None:
        L.new(surface, o.inputs["Surface"])
    if volume is not None:
        L.new(volume, o.inputs["Volume"])
    if displacement is not None:
        L.new(displacement, o.inputs["Displacement"])
    return o


# --------------------------------------------------------------------- Earth
def earth_surface():
    """NASA SVS Blue Marble colour, ocean glint from a land/ocean mask,
    luminance-derived terrain bump on land."""
    m, N, L = _nodes("Earth_Surface")
    uv = N.new("ShaderNodeTexCoord")
    col = N.new("ShaderNodeTexImage")
    col.image = load_image("earth_color_8k.jpg")
    col.interpolation = "Cubic"
    mask = N.new("ShaderNodeTexImage")
    mask.image = load_image("earth_ocean_mask_4k.png", "Non-Color")
    for n in (col, mask):
        L.new(uv.outputs["UV"], n.inputs["Vector"])
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    # Oceans: water roughness ~0.25 at this scale gives the broad sun glint;
    # land: rough diffuse.
    rough = N.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.85
    rough.inputs["To Max"].default_value = 0.22
    L.new(mask.outputs["Color"], rough.inputs["Value"])
    L.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
    spec = N.new("ShaderNodeMapRange")
    spec.inputs["To Min"].default_value = 0.2
    spec.inputs["To Max"].default_value = 0.6
    L.new(mask.outputs["Color"], spec.inputs["Value"])
    L.new(spec.outputs["Result"], bsdf.inputs["Specular IOR Level"])
    # slightly darken & saturate oceans (the source map is art-directed light)
    hsv = N.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 1.08
    hsv.inputs["Value"].default_value = 0.85
    L.new(col.outputs["Color"], hsv.inputs["Color"])
    L.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
    # terrain relief: bump from image luminance, land only
    bw = N.new("ShaderNodeRGBToBW")
    L.new(col.outputs["Color"], bw.inputs["Color"])
    inv = N.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    L.new(mask.outputs["Color"], inv.inputs[1])
    bstr = N.new("ShaderNodeMath")
    bstr.operation = "MULTIPLY"
    bstr.inputs[1].default_value = 0.25
    L.new(inv.outputs[0], bstr.inputs[0])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.004
    L.new(bstr.outputs[0], bump.inputs["Strength"])
    L.new(bw.outputs["Val"], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _out(N, L, bsdf.outputs["BSDF"])
    return m


def earth_clouds():
    """Separate cloud shell (alpha extracted from NASA SVS imagery). It casts
    real shadows onto the surface below."""
    m, N, L = _nodes("Earth_Clouds")
    uv = N.new("ShaderNodeTexCoord")
    img = N.new("ShaderNodeTexImage")
    img.image = load_image("earth_clouds_alpha_8k.png", "Non-Color")
    img.interpolation = "Cubic"
    L.new(uv.outputs["UV"], img.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB")  # kills coastline residue, firms up clouds
    ramp.color_ramp.elements[0].position = 0.12
    ramp.color_ramp.elements[1].position = 0.75
    L.new(img.outputs["Color"], ramp.inputs["Fac"])
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.92, 0.93, 0.95, 1)
    bsdf.inputs["Roughness"].default_value = 0.9
    bsdf.inputs["Subsurface Weight"].default_value = 0.0
    L.new(ramp.outputs["Color"], bsdf.inputs["Alpha"])
    _out(N, L, bsdf.outputs["BSDF"])
    return m


def atmosphere(density=1.0, unit_km=1000.0):
    """unit_km: kilometres per Blender unit in the scene using it."""
    """Rayleigh + Mie scattering volume in a thin shell. Density falls off
    exponentially with altitude (scale height ~8 km, exaggerated for camera
    distance), scattering coefficients proportional to 1/lambda^4."""
    m, N, L = _nodes(f"Atmosphere_{unit_km:g}km")
    geo = N.new("ShaderNodeNewGeometry")
    obj = N.new("ShaderNodeTexCoord")
    length = N.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    L.new(obj.outputs["Object"], length.inputs[0])
    # altitude above the planet surface (object space radius 1.0 = surface)
    alt = N.new("ShaderNodeMath")
    alt.operation = "SUBTRACT"
    alt.inputs[1].default_value = 1.0
    L.new(length.outputs["Value"], alt.inputs[0])
    hs = N.new("ShaderNodeMath")
    hs.operation = "DIVIDE"
    hs.inputs[1].default_value = 0.0045  # scale height in planet radii (exaggerated x1.6)
    L.new(alt.outputs[0], hs.inputs[0])
    neg = N.new("ShaderNodeMath")
    neg.operation = "MULTIPLY"
    neg.inputs[1].default_value = -1.0
    L.new(hs.outputs[0], neg.inputs[0])
    ex = N.new("ShaderNodeMath")
    ex.operation = "EXPONENT"
    L.new(neg.outputs[0], ex.inputs[0])
    dens = N.new("ShaderNodeMath")
    dens.operation = "MULTIPLY"
    dens.inputs[1].default_value = 5.0 * density * unit_km / 1000.0  # zenith optical depth ~0.15 (blue)
    L.new(ex.outputs[0], dens.inputs[0])
    # Rayleigh colour: relative 1/lambda^4 for 680/550/440 nm
    ray = N.new("ShaderNodeVolumeScatter")
    ray.inputs["Color"].default_value = (0.20, 0.47, 1.0, 1)
    ray.inputs["Anisotropy"].default_value = 0.0
    L.new(dens.outputs[0], ray.inputs["Density"])
    mie_d = N.new("ShaderNodeMath")
    mie_d.operation = "MULTIPLY"
    mie_d.inputs[1].default_value = 0.10
    L.new(dens.outputs[0], mie_d.inputs[0])
    mie = N.new("ShaderNodeVolumeScatter")
    mie.inputs["Color"].default_value = (1, 0.95, 0.9, 1)
    mie.inputs["Anisotropy"].default_value = 0.76
    L.new(mie_d.outputs[0], mie.inputs["Density"])
    add = N.new("ShaderNodeAddShader")
    L.new(ray.outputs[0], add.inputs[0])
    L.new(mie.outputs[0], add.inputs[1])
    _out(N, L, volume=add.outputs[0])
    return m


def atmosphere_glow():
    """Cheap surface rim used for the upper-atmosphere airglow seen in night
    scenes (OI 557.7 nm green line ~95 km altitude). Emission strength scales
    with grazing angle, as a thin emitting layer does."""
    m, N, L = _nodes("Airglow")
    lw = N.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.08
    pw = N.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 3.0
    L.new(lw.outputs["Facing"], pw.inputs[0])
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.35, 1.0, 0.45, 1)
    mul = N.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 0.35
    L.new(pw.outputs[0], mul.inputs[0])
    L.new(mul.outputs[0], em.inputs["Strength"])
    tr = N.new("ShaderNodeBsdfTransparent")
    add = N.new("ShaderNodeAddShader")
    L.new(tr.outputs[0], add.inputs[0])
    L.new(em.outputs[0], add.inputs[1])
    _out(N, L, add.outputs[0])
    return m


# ---------------------------------------------------------------------- Rock
def rock(name="Meteoroid_Rock", texset="dark_rock", tint=(1, 1, 1, 1),
         scale=2.0, heat=False, albedo=1.0, travel=(0, -1, 0)):
    """Photo-scanned PBR rock (Poly Haven CC0): albedo, roughness, normal.
    Triplanar (box) projection so it works on any procedural mesh.
    heat=True adds a blackbody ablation glow on the leading face."""
    m, N, L = _nodes(name)
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale,) * 3
    L.new(tc.outputs["Object"], mp.inputs["Vector"])

    def img(suffix, cs):
        t = N.new("ShaderNodeTexImage")
        ext = "png" if suffix == "disp" else "jpg"
        t.image = load_image(f"{texset}_{suffix}_2k.{ext}", cs)
        t.projection = "BOX"
        t.projection_blend = 0.3
        L.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t

    dif, rgh, nor = img("diff", "sRGB"), img("rough", "Non-Color"), img("nor_gl", "Non-Color")
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    mul = N.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    L.new(dif.outputs["Color"], mul.inputs["A"])
    mul.inputs["B"].default_value = tuple(c * albedo for c in tint[:3]) + (1,)
    L.new(mul.outputs["Result"], bsdf.inputs["Base Color"])
    L.new(rgh.outputs["Color"], bsdf.inputs["Roughness"])
    nm = N.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.2
    L.new(nor.outputs["Color"], nm.inputs["Color"])
    L.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    surf = bsdf.outputs["BSDF"]
    if heat:
        # Heat factor = how much the surface faces the direction of flight
        # (world space, so the rock may tumble freely).
        geo = N.new("ShaderNodeNewGeometry")
        dot = N.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        dot.inputs[1].default_value = travel  # world-space direction of flight
        L.new(geo.outputs["Normal"], dot.inputs[0])
        noise = N.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 6.0
        noise.inputs["Detail"].default_value = 6.0
        L.new(tc.outputs["Object"], noise.inputs["Vector"])
        hn = N.new("ShaderNodeMath")
        hn.operation = "MULTIPLY_ADD"
        hn.inputs[2].default_value = -0.15
        L.new(dot.outputs["Value"], hn.inputs[0])
        L.new(noise.outputs["Fac"], hn.inputs[1])
        ramp = N.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value = 0.05
        ramp.inputs["From Max"].default_value = 0.75
        L.new(hn.outputs[0], ramp.inputs["Value"])
        bb = N.new("ShaderNodeBlackbody")
        tmp = N.new("ShaderNodeMapRange")
        tmp.inputs["To Min"].default_value = 1100
        tmp.inputs["To Max"].default_value = 2600
        L.new(ramp.outputs["Result"], tmp.inputs["Value"])
        L.new(tmp.outputs["Result"], bb.inputs["Temperature"])
        em = N.new("ShaderNodeEmission")
        L.new(bb.outputs["Color"], em.inputs["Color"])
        st = N.new("ShaderNodeMath")
        st.operation = "POWER"
        st.inputs[1].default_value = 2.0
        L.new(ramp.outputs["Result"], st.inputs[0])
        st2 = N.new("ShaderNodeMath")
        st2.operation = "MULTIPLY"
        st2.inputs[1].default_value = 40.0
        st2.name = "HeatStrength"
        L.new(st.outputs[0], st2.inputs[0])
        L.new(st2.outputs[0], em.inputs["Strength"])
        add = N.new("ShaderNodeAddShader")
        L.new(surf, add.inputs[0])
        L.new(em.outputs[0], add.inputs[1])
        surf = add.outputs[0]
    _out(N, L, surf)
    return m


# ---------------------------------------------------------- Meteor emission
def plasma(name="Plasma", color=(1.0, 0.85, 0.55), strength=30.0, falloff=2.0):
    """Shock-layer plasma / ionised trail: emission volume whose density falls
    off from the object's core, broken up by animated 4D noise."""
    m, N, L = _nodes(name)
    tc = N.new("ShaderNodeTexCoord")
    ln = N.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    L.new(tc.outputs["Object"], ln.inputs[0])
    fo = N.new("ShaderNodeMapRange")
    fo.inputs["From Min"].default_value = 1.0
    fo.inputs["From Max"].default_value = 0.0
    L.new(ln.outputs["Value"], fo.inputs["Value"])
    pw = N.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = falloff
    L.new(fo.outputs["Result"], pw.inputs[0])
    noise = N.new("ShaderNodeTexNoise")
    noise.noise_dimensions = "4D"
    noise.inputs["Scale"].default_value = 3.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.6
    noise.name = "PlasmaNoise"
    L.new(tc.outputs["Object"], noise.inputs["Vector"])
    nm = N.new("ShaderNodeMath")
    nm.operation = "MULTIPLY"
    L.new(pw.outputs[0], nm.inputs[0])
    L.new(noise.outputs["Fac"], nm.inputs[1])
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = color + (1,)
    st = N.new("ShaderNodeMath")
    st.operation = "MULTIPLY"
    st.inputs[1].default_value = strength
    st.name = "PlasmaStrength"
    L.new(nm.outputs[0], st.inputs[0])
    L.new(st.outputs[0], em.inputs["Strength"])
    # Emission in a volume: use Principled Volume's emission
    vol = N.new("ShaderNodeVolumePrincipled")
    vol.inputs["Density"].default_value = 0.0
    vol.inputs["Emission Color"].default_value = color + (1,)
    L.new(st.outputs[0], vol.inputs["Emission Strength"])
    _out(N, L, volume=vol.outputs[0])
    return m


def trail(name="Trail", color=(1.0, 0.75, 0.4), strength=12.0, tail_color=(0.35, 1.0, 0.5)):
    """Surface emission for meteor trails, mapped along the trail's UV.U
    (0 = head, 1 = tail). Head is hot white/yellow; the persistent train
    fades through green (atomic oxygen 557.7 nm), as recorded in real meteor
    spectra."""
    m, N, L = _nodes(name)
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["UV"], sep.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (1.0, 0.97, 0.9, 1)
    cr.elements[1].position = 1.0
    cr.elements[1].color = tail_color + (1,)
    e = cr.elements.new(0.12)
    e.color = color + (1,)
    L.new(sep.outputs["X"], ramp.inputs["Fac"])
    # strength: falls off along the trail and across its width (V)
    fall = N.new("ShaderNodeMath")
    fall.operation = "SUBTRACT"
    fall.inputs[0].default_value = 1.0
    L.new(sep.outputs["X"], fall.inputs[1])
    fp = N.new("ShaderNodeMath")
    fp.operation = "POWER"
    fp.inputs[1].default_value = 2.5
    L.new(fall.outputs[0], fp.inputs[0])
    lw = N.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    core = N.new("ShaderNodeMath")
    core.operation = "SUBTRACT"
    core.inputs[0].default_value = 1.0
    L.new(lw.outputs["Facing"], core.inputs[1])
    cp = N.new("ShaderNodeMath")
    cp.operation = "POWER"
    cp.inputs[1].default_value = 3.0
    L.new(core.outputs[0], cp.inputs[0])
    noise = N.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 25.0
    noise.inputs["Detail"].default_value = 4.0
    L.new(tc.outputs["UV"], noise.inputs["Vector"])
    nmap = N.new("ShaderNodeMapRange")
    nmap.inputs["To Min"].default_value = 0.6
    nmap.inputs["To Max"].default_value = 1.3
    L.new(noise.outputs["Fac"], nmap.inputs["Value"])
    a = N.new("ShaderNodeMath")
    a.operation = "MULTIPLY"
    L.new(fp.outputs[0], a.inputs[0])
    L.new(cp.outputs[0], a.inputs[1])
    b = N.new("ShaderNodeMath")
    b.operation = "MULTIPLY"
    L.new(a.outputs[0], b.inputs[0])
    L.new(nmap.outputs["Result"], b.inputs[1])
    st = N.new("ShaderNodeMath")
    st.operation = "MULTIPLY"
    st.inputs[1].default_value = strength
    st.name = "TrailStrength"
    L.new(b.outputs[0], st.inputs[0])
    em = N.new("ShaderNodeEmission")
    L.new(ramp.outputs["Color"], em.inputs["Color"])
    L.new(st.outputs[0], em.inputs["Strength"])
    tr = N.new("ShaderNodeBsdfTransparent")
    add = N.new("ShaderNodeAddShader")
    L.new(tr.outputs[0], add.inputs[0])
    L.new(em.outputs[0], add.inputs[1])
    _out(N, L, add.outputs[0])
    return m


def smoke(name="Smoke", density=2.0):
    """Ablation smoke / dust train: scattering + absorbing volume with
    animated noise; density fades with distance from the trail axis."""
    m, N, L = _nodes(name)
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sep.inputs["Vector"])
    noise = N.new("ShaderNodeTexNoise")
    noise.noise_dimensions = "4D"
    noise.inputs["Scale"].default_value = 4.0
    noise.inputs["Detail"].default_value = 10.0
    noise.inputs["Roughness"].default_value = 0.65
    noise.name = "SmokeNoise"
    L.new(tc.outputs["Object"], noise.inputs["Vector"])
    # radial falloff in object XY
    # radial distance from the trail axis, normalised (Generated XY 0..1)
    cen = N.new("ShaderNodeVectorMath")
    cen.operation = "MULTIPLY_ADD"
    cen.inputs[1].default_value = (2.0, 2.0, 0.0)
    cen.inputs[2].default_value = (-1.0, -1.0, 0.0)
    L.new(tc.outputs["Generated"], cen.inputs[0])
    ln = N.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    L.new(cen.outputs[0], ln.inputs[0])
    rf = N.new("ShaderNodeMapRange")
    rf.inputs["From Min"].default_value = 1.0
    rf.inputs["From Max"].default_value = 0.0
    L.new(ln.outputs["Value"], rf.inputs["Value"])
    # longitudinal fade (Generated Z: 0 head .. 1 tail)
    lf = N.new("ShaderNodeMapRange")
    lf.inputs["From Min"].default_value = 1.0
    lf.inputs["From Max"].default_value = 0.0
    L.new(sep.outputs["Z"], lf.inputs["Value"])
    n2 = N.new("ShaderNodeMapRange")
    n2.inputs["From Min"].default_value = 0.42
    n2.inputs["From Max"].default_value = 0.75
    L.new(noise.outputs["Fac"], n2.inputs["Value"])
    m1 = N.new("ShaderNodeMath")
    m1.operation = "MULTIPLY"
    L.new(rf.outputs["Result"], m1.inputs[0])
    L.new(lf.outputs["Result"], m1.inputs[1])
    m2 = N.new("ShaderNodeMath")
    m2.operation = "MULTIPLY"
    L.new(m1.outputs[0], m2.inputs[0])
    L.new(n2.outputs["Result"], m2.inputs[1])
    m3 = N.new("ShaderNodeMath")
    m3.operation = "MULTIPLY"
    m3.inputs[1].default_value = density
    m3.name = "SmokeDensity"
    L.new(m2.outputs[0], m3.inputs[0])
    vol = N.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.55, 0.52, 0.5, 1)
    vol.inputs["Absorption Color"].default_value = (0.1, 0.09, 0.08, 1)
    vol.inputs["Anisotropy"].default_value = 0.3
    L.new(m3.outputs[0], vol.inputs["Density"])
    # faint heat glow near the head
    hg = N.new("ShaderNodeMath")
    hg.operation = "POWER"
    hg.inputs[1].default_value = 8.0
    L.new(lf.outputs["Result"], hg.inputs[0])
    hg2 = N.new("ShaderNodeMath")
    hg2.operation = "MULTIPLY"
    L.new(hg.outputs[0], hg2.inputs[0])
    L.new(m2.outputs[0], hg2.inputs[1])
    hg3 = N.new("ShaderNodeMath")
    hg3.operation = "MULTIPLY"
    hg3.inputs[1].default_value = 0.6
    L.new(hg2.outputs[0], hg3.inputs[0])
    vol.inputs["Emission Color"].default_value = (1.0, 0.55, 0.2, 1)
    L.new(hg3.outputs[0], vol.inputs["Emission Strength"])
    _out(N, L, volume=vol.outputs[0])
    return m


def emissive(name, color, strength):
    m, N, L = _nodes(name)
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = tuple(color) + (1,)
    em.inputs["Strength"].default_value = strength
    _out(N, L, em.outputs[0])
    return m


def text_metal(name="Title_Metal"):
    """Brushed metallic lettering with a faint warm self-illumination so it
    reads against a black sky."""
    m, N, L = _nodes(name)
    b = N.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (0.95, 0.93, 0.88, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.28
    b.inputs["Emission Color"].default_value = (1.0, 0.9, 0.75, 1)
    b.inputs["Emission Strength"].default_value = 0.6
    _out(N, L, b.outputs["BSDF"])
    return m


def ground(name="Ground"):
    """Night landscape: rough soil/rock with photo-scanned texture."""
    return rock(name, texset="rock_face", tint=(0.35, 0.33, 0.32, 1), scale=0.4)
