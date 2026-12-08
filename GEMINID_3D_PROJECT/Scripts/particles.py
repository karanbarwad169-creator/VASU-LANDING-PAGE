"""Particle systems built with Geometry Nodes.

Each particle's state is computed analytically from its birth frame
(position = emitter(birth) + velocity * age + drag/turbulence), so any frame
can be rendered independently and in parallel - no cache baking needed, and
everything stays editable in the .blend (Modifier panel -> inputs).
"""
import bpy


def _sock(tree, name, kind, in_out="INPUT", default=None):
    s = tree.interface.new_socket(name, in_out=in_out, socket_type=kind)
    if default is not None and in_out == "INPUT":
        s.default_value = default
    return s


def _math(N, L, op, a=None, b=None, va=None, vb=None):
    n = N.new("ShaderNodeMath")
    n.operation = op
    if a is not None:
        L.new(a, n.inputs[0])
    elif va is not None:
        n.inputs[0].default_value = va
    if b is not None:
        L.new(b, n.inputs[1])
    elif vb is not None:
        n.inputs[1].default_value = vb
    return n.outputs[0]


def _vmath(N, L, op, a=None, b=None, scale=None, vb=None):
    n = N.new("ShaderNodeVectorMath")
    n.operation = op
    if a is not None:
        L.new(a, n.inputs[0])
    if b is not None:
        L.new(b, n.inputs[1])
    elif vb is not None:
        n.inputs[1].default_value = vb
    if scale is not None:
        if isinstance(scale, (int, float)):
            n.inputs["Scale"].default_value = scale
        else:
            L.new(scale, n.inputs["Scale"])
    return n.outputs[0] if op not in ("LENGTH", "DOT_PRODUCT") else n.outputs["Value"]


def _rand(N, L, idx, kind, seed, lo=None, hi=None):
    r = N.new("FunctionNodeRandomValue")
    r.data_type = kind

    def sock(coll, name):
        return next(x for x in coll if x.name == name and x.enabled)
    L.new(idx, r.inputs["ID"])
    r.inputs["Seed"].default_value = seed
    sock(r.inputs, "Min").default_value = lo
    sock(r.inputs, "Max").default_value = hi
    return sock(r.outputs, "Value")


def particle_tree(name="GN_Particles"):
    """Generic stateless emitter.

    Inputs: Count, Start/End frame of emission, Lifetime, Emitter Start,
    Emitter Velocity (units/frame), Velocity, Velocity Random, Drag,
    Turbulence, Size, Instance (object), Seed.
    Each particle stores 'age_frac' (0..1) for shading.
    """
    t = bpy.data.node_groups.new(name, "GeometryNodeTree")
    t.is_modifier = True
    _sock(t, "Geometry", "NodeSocketGeometry")
    ins = {
        "Count": ("NodeSocketInt", 2000),
        "Emit Start": ("NodeSocketFloat", 1.0),
        "Emit End": ("NodeSocketFloat", 150.0),
        "Lifetime": ("NodeSocketFloat", 30.0),
        "Emitter Start": ("NodeSocketVector", (0, 0, 0)),
        "Emitter Velocity": ("NodeSocketVector", (0, 0, 0)),
        "Emitter Radius": ("NodeSocketFloat", 0.2),
        "Velocity": ("NodeSocketVector", (0, 0, 1)),
        "Velocity Random": ("NodeSocketFloat", 0.2),
        "Drag": ("NodeSocketFloat", 0.0),
        "Turbulence": ("NodeSocketFloat", 0.0),
        "Size": ("NodeSocketFloat", 0.02),
        "Size Random": ("NodeSocketFloat", 0.5),
        "Seed": ("NodeSocketInt", 0),
    }
    for k, (kind, d) in ins.items():
        _sock(t, k, kind, default=d)
    _sock(t, "Instance", "NodeSocketObject")
    _sock(t, "Geometry", "NodeSocketGeometry", "OUTPUT")

    N, L = t.nodes, t.links
    gi = N.new("NodeGroupInput")
    go = N.new("NodeGroupOutput")
    I = gi.outputs

    line = N.new("GeometryNodeMeshLine")
    L.new(I["Count"], line.inputs["Count"])
    pts = N.new("GeometryNodeMeshToPoints")
    L.new(line.outputs["Mesh"], pts.inputs["Mesh"])
    geo = pts.outputs["Points"]

    idx = N.new("GeometryNodeInputIndex").outputs[0]
    time = N.new("GeometryNodeInputSceneTime")
    frame = time.outputs["Frame"]

    # birth frame uniformly spread over the emission window
    u = _rand(N, L, idx, "FLOAT", 11, 0.0, 1.0)
    span = _math(N, L, "SUBTRACT", I["Emit End"], I["Emit Start"])
    birth = _math(N, L, "MULTIPLY_ADD", u, span)
    L.new(I["Emit Start"], birth.node.inputs[2])
    age = _math(N, L, "SUBTRACT", frame, birth)
    age_frac = _math(N, L, "DIVIDE", age, I["Lifetime"])
    # alive: 0 <= age_frac < 1
    a1 = _math(N, L, "GREATER_THAN", age, vb=0.0)
    a2 = _math(N, L, "LESS_THAN", age_frac, vb=1.0)
    alive = _math(N, L, "MULTIPLY", a1, a2)
    dead = _math(N, L, "LESS_THAN", alive, vb=0.5)

    # emitter position at birth (linear path) + random offset in a sphere
    epos = _vmath(N, L, "SCALE", I["Emitter Velocity"], scale=birth)
    epos = _vmath(N, L, "ADD", epos, I["Emitter Start"])
    roff = _rand(N, L, idx, "FLOAT_VECTOR", 21, (-1, -1, -1), (1, 1, 1))
    roff = _vmath(N, L, "SCALE", roff, scale=I["Emitter Radius"])
    p0 = _vmath(N, L, "ADD", epos, roff)

    # velocity = base * (1 + rnd) + rnd vector
    rv = _rand(N, L, idx, "FLOAT_VECTOR", 31, (-1, -1, -1), (1, 1, 1))
    vlen = _vmath(N, L, "LENGTH", I["Velocity"])
    rmag = _math(N, L, "MULTIPLY", vlen, I["Velocity Random"])
    rv = _vmath(N, L, "SCALE", rv, scale=rmag)
    v = _vmath(N, L, "ADD", I["Velocity"], rv)
    # drag: distance travelled = v * (1 - exp(-k*age)) / k  (k>0) else v*age
    k = _math(N, L, "MAXIMUM", I["Drag"], vb=1e-4)
    ka = _math(N, L, "MULTIPLY", k, age)
    nk = _math(N, L, "MULTIPLY", ka, vb=-1.0)
    ex = _math(N, L, "EXPONENT", nk)
    one_m = _math(N, L, "SUBTRACT", va=1.0, b=ex)
    dist = _math(N, L, "DIVIDE", one_m, k)
    disp = _vmath(N, L, "SCALE", v, scale=dist)
    pos = _vmath(N, L, "ADD", p0, disp)
    # turbulence: 4D noise offset growing with age
    nz = N.new("ShaderNodeTexNoise")
    nz.noise_dimensions = "4D"
    nz.inputs["Scale"].default_value = 0.8
    L.new(pos, nz.inputs["Vector"])
    w = _math(N, L, "MULTIPLY", frame, vb=0.02)
    L.new(w, nz.inputs["W"])
    nv = _vmath(N, L, "SUBTRACT", nz.outputs["Color"], vb=(0.5, 0.5, 0.5))
    tscale = _math(N, L, "MULTIPLY", I["Turbulence"], age_frac)
    nv = _vmath(N, L, "SCALE", nv, scale=tscale)
    pos = _vmath(N, L, "ADD", pos, nv)

    setp = N.new("GeometryNodeSetPosition")
    L.new(geo, setp.inputs["Geometry"])
    L.new(pos, setp.inputs["Position"])
    dele = N.new("GeometryNodeDeleteGeometry")
    dele.domain = "POINT"
    L.new(setp.outputs[0], dele.inputs["Geometry"])
    L.new(dead, dele.inputs["Selection"])

    store = N.new("GeometryNodeStoreNamedAttribute")
    store.data_type = "FLOAT"
    store.domain = "POINT"
    store.inputs["Name"].default_value = "age_frac"
    L.new(dele.outputs[0], store.inputs["Geometry"])
    L.new(age_frac, store.inputs["Value"])

    # size shrinks with age, random per particle
    sr = _rand(N, L, idx, "FLOAT", 41, 0.0, 1.0)
    sr = _math(N, L, "MULTIPLY", sr, I["Size Random"])
    s1 = _math(N, L, "SUBTRACT", va=1.0, b=sr)
    shrink = _math(N, L, "SUBTRACT", va=1.0, b=age_frac)
    shrink = _math(N, L, "POWER", shrink, vb=0.6)
    sz = _math(N, L, "MULTIPLY", s1, shrink)
    sz = _math(N, L, "MULTIPLY", sz, I["Size"])

    oi = N.new("GeometryNodeObjectInfo")
    oi.transform_space = "ORIGINAL"
    L.new(I["Instance"], oi.inputs["Object"])
    inst = N.new("GeometryNodeInstanceOnPoints")
    L.new(store.outputs[0], inst.inputs["Points"])
    L.new(oi.outputs["Geometry"], inst.inputs["Instance"])
    L.new(sz, inst.inputs["Scale"])
    rrot = _rand(N, L, idx, "FLOAT_VECTOR", 51, (0, 0, 0), (6.283, 6.283, 6.283))
    L.new(rrot, inst.inputs["Rotation"])
    L.new(inst.outputs[0], go.inputs[0])
    return t


def add_particles(sc, name, instance, material=None, **inputs):
    """Create an emitter object carrying the particle GN modifier."""
    me = bpy.data.meshes.new(name)
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    tree = bpy.data.node_groups.get("GN_Particles") or particle_tree()
    mod = ob.modifiers.new("Particles", "NODES")
    mod.node_group = tree
    def set_input(identifier, value):
        props = getattr(mod, "properties", None)
        if props is not None and hasattr(props, "inputs"):  # Blender 5.x
            getattr(props.inputs, identifier).value = value
        else:  # Blender 4.x
            mod[identifier] = value

    for item in tree.interface.items_tree:
        if item.in_out == "INPUT" and item.name in inputs:
            set_input(item.identifier, inputs.pop(item.name))
        elif item.in_out == "INPUT" and item.name == "Instance":
            set_input(item.identifier, instance)
    if inputs:
        raise KeyError(f"unknown particle inputs {list(inputs)}")
    instance.hide_render = True
    instance.hide_viewport = False
    if material is not None and not instance.data.materials:
        instance.data.materials.append(material)
    return ob


def spark_material(name="Spark", color=(1.0, 0.7, 0.35), strength=25.0, cool=(1.0, 0.25, 0.05)):
    """Incandescent ablation droplets: hot (white-yellow) at birth, cooling
    to dull red as they age (reads the per-instance 'age_frac')."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    N.clear()
    at = N.new("ShaderNodeAttribute")
    at.attribute_type = "INSTANCER"
    at.attribute_name = "age_frac"
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (1, 0.95, 0.85, 1)
    ramp.color_ramp.elements[1].color = cool + (1,)
    e = ramp.color_ramp.elements.new(0.25)
    e.color = color + (1,)
    L.new(at.outputs["Fac"], ramp.inputs["Fac"])
    inv = N.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    L.new(at.outputs["Fac"], inv.inputs[1])
    pw = N.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 2.0
    L.new(inv.outputs[0], pw.inputs[0])
    st = N.new("ShaderNodeMath")
    st.operation = "MULTIPLY"
    st.inputs[1].default_value = strength
    L.new(pw.outputs[0], st.inputs[0])
    em = N.new("ShaderNodeEmission")
    L.new(ramp.outputs["Color"], em.inputs["Color"])
    L.new(st.outputs[0], em.inputs["Strength"])
    o = N.new("ShaderNodeOutputMaterial")
    L.new(em.outputs[0], o.inputs["Surface"])
    return m


def dust_material(name="Dust", color=(0.5, 0.45, 0.4), glow=0.0):
    """Sunlit dust grains (diffuse), optional faint forward-scatter glow."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N.get("Principled BSDF")
    b.inputs["Base Color"].default_value = color + (1,)
    b.inputs["Roughness"].default_value = 0.95
    if glow:
        b.inputs["Emission Color"].default_value = (1.0, 0.85, 0.7, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m
