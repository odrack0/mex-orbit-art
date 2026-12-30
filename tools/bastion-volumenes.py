"""Bastion-10: NPC mecanico de simetria radial (chasis de dos discos, torre hexagonal con reactor,
tres placas de blindaje y seis patas en pua), construido por codigo.

Uso:
    blender --background --factory-startup --python tools/bastion-volumenes.py -- <carpeta de salida>

    SIN_TEXTURA=1   solo la forma: materiales planos y renders (rapido, para afinar la silueta)

Deja en la carpeta: bastion-10-juego.glb (el asset del cliente), texturas/, renders/, reporte.txt.

Ejes: frente hacia +Y, alto en Z. Unidad = el radio hasta la punta de las puas. Las medidas salen de
concepto/geometria.webp.

Es de superficie dura y son tres primitivas:
    torno()  perfil (radio, alto) girado con N lados: los discos del chasis, la torre y el reactor (N = 6)
    tubo()   seccion barrida entre dos puntos; con 4 lados es una caja que se afila: brazos, puas, pistones
    placa()  losa de blindaje con las esquinas de arriba en chaflan, recostada contra la torre
Todo se repite cada 60 grados: una pata por cara de la torre, y en caras alternas placa o panel abierto.
"""
import bpy
import bmesh
import os
import sys
from math import cos, pi, radians, sin, sqrt
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"

# ----------------------------------------------------------------- diales de forma
PATAS = 6                   # una cada 60 grados; la primera mira al frente (+Y)
DISCO_LADOS = 30
# perfiles (radio, alto) de abajo arriba
DISCO_BAJO = [(0.36, 0.00), (0.45, 0.03), (0.47, 0.06), (0.47, 0.13), (0.462, 0.15)]
RANURA = [(0.462, 0.15), (0.462, 0.185)]            # la ranura de luz entre los dos discos
DISCO_ALTO = [(0.49, 0.185), (0.53, 0.21), (0.53, 0.29), (0.50, 0.32)]
TORRE = [(0.300, 0.32), (0.300, 0.36), (0.285, 0.38), (0.250, 0.92)]      # hexagono: radio a la esquina
COLLAR = [(0.275, 0.88), (0.275, 0.96), (0.225, 0.985)]                   # el marco rojo del reactor
REACTOR = [(0.205, 0.96), (0.205, 1.02), (0.185, 1.04)]

PLACA_Z = (0.35, 1.01)      # de donde a donde sube el blindaje
PLACA_RADIO = (0.420, 0.300)    # distancia al eje abajo y arriba: se recuesta contra la torre
PLACA_ANCHO = (0.235, 0.165)    # medio ancho abajo y arriba
PLACA_CHAFLAN = 0.065
PLACA_GROSOR = 0.055

HOMBRO = (0.545, 0.250)     # (radio, alto) de la articulacion con el chasis
RODILLA = (0.790, 0.215)
PUNTA = (1.000, -0.240)
BRAZO = ((0.070, 0.050), (0.056, 0.042))    # medio ancho y medio alto en el hombro y en la rodilla
PUA = 0.050                 # medio lado de la pua donde nace
ROTULA = (0.056, 0.074)     # radio y medio largo de las articulaciones

PISTON_ABRE = 23.0          # grados a cada lado del panel abierto
PISTON = ((0.440, 0.32), (0.315, 0.82))     # (radio, alto) del pie y de la cabeza
PISTON_RADIO = (0.030, 0.019)               # camisa y vastago


# ----------------------------------------------------------------- primitivas
_cuenta = [0]


def _tono():
    _cuenta[0] += 1
    return (_cuenta[0] * 0.618034) % 1.0


def _marca(C, v, u, w, borde, tono):
    v[C["fu"]], v[C["fv"]], v[C["borde"]], v[C["tono"]] = u, w, borde, tono


def polar(th, r, z, t=0.0):
    """Punto a radio r y alto z en la direccion th, desplazado t a lo ancho (tangente)."""
    return Vector((r * cos(th) - t * sin(th), r * sin(th) + t * cos(th), z))


def torno(bm, C, mat, perfil, lados, giro=0.0, tapa_abajo=True, tapa_arriba=True):
    tono = _tono()
    anillos = []
    for j, (r, z) in enumerate(perfil):
        fila = []
        for i in range(lados):
            vt = bm.verts.new(polar(giro + 2 * pi * i / lados, r, z))
            _marca(C, vt, j / max(1, len(perfil) - 1), i / lados, 0.0, tono)
            fila.append(vt)
        anillos.append(fila)
    for j in range(len(anillos) - 1):
        for i in range(lados):
            i2 = (i + 1) % lados
            bm.faces.new((anillos[j][i], anillos[j][i2], anillos[j + 1][i2], anillos[j + 1][i])).material_index = mat
    if tapa_abajo:
        bm.faces.new(anillos[0][::-1]).material_index = mat
    if tapa_arriba:
        bm.faces.new(anillos[-1]).material_index = mat


def tubo(bm, C, mat, a, b, radios, lado, lados=4, cortes=(0.0, 1.0)):
    """Seccion barrida de a a b. radios(u) -> (medio ancho, medio alto); `lado` dice hacia donde va el ancho.
    Con 4 lados es una caja; con mas, un cilindro."""
    a, b = Vector(a), Vector(b)
    T = (b - a).normalized()
    S = Vector(lado)
    S = (S - T * S.dot(T)).normalized()
    W = T.cross(S)
    tono = _tono()
    anillos = []
    for u in cortes:
        c = a.lerp(b, u)
        rx, rz = radios(u)
        fila = []
        for i in range(lados):
            if lados == 4:
                sx, sz = ((1, 1), (-1, 1), (-1, -1), (1, -1))[i]
            else:
                sx, sz = cos(2 * pi * i / lados), sin(2 * pi * i / lados)
            vt = bm.verts.new(c + S * (rx * sx) + W * (rz * sz))
            _marca(C, vt, u, sx, 0.0, tono)
            fila.append(vt)
        anillos.append(fila)
    for j in range(len(anillos) - 1):
        for i in range(lados):
            i2 = (i + 1) % lados
            bm.faces.new((anillos[j][i], anillos[j][i2], anillos[j + 1][i2], anillos[j + 1][i])).material_index = mat
    bm.faces.new(anillos[0][::-1]).material_index = mat
    bm.faces.new(anillos[-1]).material_index = mat


def placa(bm, C, mat, th):
    z0, z1 = PLACA_Z
    w0, w1 = PLACA_ANCHO
    c = PLACA_CHAFLAN
    tono = _tono()
    contorno = [(-w0, z0), (w0, z0), (w1, z1 - c), (w1 - c, z1), (-(w1 - c), z1), (-w1, z1 - c)]
    caras = []
    for dentro in (0.0, PLACA_GROSOR):
        fila = []
        for t, z in contorno:
            k = (z - z0) / (z1 - z0)
            r = PLACA_RADIO[0] + (PLACA_RADIO[1] - PLACA_RADIO[0]) * k - dentro
            vt = bm.verts.new(polar(th, r, z, t))
            _marca(C, vt, k, t / w0, 0.0, tono)
            fila.append(vt)
        caras.append(fila)
    fuera, dentro = caras
    bm.faces.new(fuera).material_index = mat
    bm.faces.new(dentro[::-1]).material_index = mat
    n = len(contorno)
    for i in range(n):
        i2 = (i + 1) % n
        bm.faces.new((fuera[i2], fuera[i], dentro[i], dentro[i2])).material_index = mat


M_CHASIS, M_NUCLEO, M_BLINDAJE, M_PUA, M_LUZ, M_ACERO, M_ROJO = range(7)


def construir():
    bm = bmesh.new()
    # atributos para la pintura (se borran antes de exportar): fu = a lo largo de la pieza, fv = a
    # traves, tono = un azar por pieza. "borde" no se usa aqui; se deja para compartir el horneado.
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv", "borde", "tono")}
    torno(bm, C, M_CHASIS, DISCO_BAJO, DISCO_LADOS)
    torno(bm, C, M_LUZ, RANURA, DISCO_LADOS, tapa_abajo=False, tapa_arriba=False)
    torno(bm, C, M_CHASIS, DISCO_ALTO, DISCO_LADOS)
    # la torre es un hexagono con una CARA hacia cada pata: las esquinas van a medio camino
    medio = pi / PATAS
    torno(bm, C, M_NUCLEO, TORRE, PATAS, giro=pi / 2 + medio, tapa_abajo=False)
    torno(bm, C, M_ROJO, COLLAR, PATAS, giro=pi / 2 + medio, tapa_abajo=False)
    torno(bm, C, M_LUZ, REACTOR, PATAS, giro=pi / 2 + medio, tapa_abajo=False)

    for k in range(PATAS):
        th = pi / 2 + 2 * pi * k / PATAS
        tg = (-sin(th), cos(th), 0.0)
        # pata: rotula, brazo, rotula, pua
        for r, z in (HOMBRO, RODILLA):
            escala = 1.0 if (r, z) == HOMBRO else 0.82
            tubo(bm, C, M_ACERO, polar(th, r, z, -ROTULA[1] * escala), polar(th, r, z, ROTULA[1] * escala),
                 lambda u, e=escala: (ROTULA[0] * e, ROTULA[0] * e), (0, 0, 1), lados=10)
        (ax, az), (bx, bz) = BRAZO
        tubo(bm, C, M_BLINDAJE, polar(th, HOMBRO[0] - 0.02, HOMBRO[1] + 0.012), polar(th, RODILLA[0], RODILLA[1] + 0.008),
             lambda u: (ax + (bx - ax) * u, az + (bz - az) * u), tg)
        tubo(bm, C, M_PUA, polar(th, RODILLA[0], RODILLA[1] - 0.005), polar(th, *PUNTA),
             lambda u: (PUA * (1.0 - u) + 0.003, PUA * (1.0 - u) + 0.003), tg, cortes=(0.0, 0.32, 1.0))
        if k % 2:
            placa(bm, C, M_BLINDAJE, th)
        else:
            for lado in (-1, 1):
                ph = th + lado * radians(PISTON_ABRE)
                pie, cabeza = polar(ph, *PISTON[0]), polar(ph, *PISTON[1])
                tubo(bm, C, M_ACERO, pie, cabeza,
                     lambda u: (PISTON_RADIO[0 if u < 0.56 else 1],) * 2, (0, 0, 1),
                     lados=8, cortes=(0.0, 0.55, 0.56, 1.0))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("Bastion")
    bm.to_mesh(me)
    bm.free()
    for nombre, color, metal, rugoso in (("Chasis", (0.07, 0.07, 0.075), 0.4, 0.60),
                                         ("Nucleo", (0.05, 0.05, 0.055), 0.4, 0.60),
                                         ("Blindaje", (0.55, 0.52, 0.45), 0.0, 0.60),
                                         ("Pua", (0.40, 0.04, 0.04), 0.0, 0.50),
                                         ("Luz", (1.00, 0.25, 0.05), 0.0, 0.30),
                                         ("Acero", (0.22, 0.22, 0.24), 0.6, 0.40),
                                         ("Rojo", (0.35, 0.03, 0.03), 0.0, 0.50)):
        m = bpy.data.materials.new(nombre)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rugoso
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=radians(28.0))
    ob = bpy.data.objects.new("Bastion", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------- texturas
# Los colores se calibran en el BESTIARIO: el sol del juego es calido y le suma rojo a todo.
TEX_LADO = 1024
TEX_MUESTRAS = 8
TEX_MARGEN = 3
TEX_ISLA = 0.004
RELIEVE = 0.006

HIERRO = (0.030, 0.030, 0.034)          # el chasis en sombra
HIERRO_CLARO = (0.110, 0.108, 0.112)    # el chasis gastado
MARFIL = (0.50, 0.47, 0.40)             # la pintura del blindaje
MARFIL_SUCIO = (0.30, 0.27, 0.22)
GRANATE = (0.30, 0.020, 0.022)          # franjas, marcos y puas
LUZ = (1.00, 0.22, 0.03)                # lo que emite: reactor, ranura del chasis y los tres pilotos
ACERO_PULIDO = (0.34, 0.34, 0.36)       # el vastago del piston
JUNTAS = 12                 # juntas de panel alrededor del chasis
DESCONCHADO = 0.70          # umbral del ruido: menos = mas pintura saltada
FRANJAS = ((0.70, 0.77), (0.82, 0.89))  # donde caen las dos franjas granate, a lo alto de la placa
REACTOR_ANILLOS = 3.0       # hexagonos concentricos del reactor
REACTOR_LUZ = 1.0
RANURA_LUZ = 1.0
PILOTOS_LUZ = 1.0


def _arbol(mat):
    N, L = mat.node_tree.nodes, mat.node_tree.links
    N.clear()

    def pon(entrada, v):
        if isinstance(v, bpy.types.NodeSocket):
            L.new(v, entrada)
        else:
            entrada.default_value = v

    def mate(op, a, b=0.0, c=0.0, tope=False):
        n = N.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = tope
        for entrada, v in zip(n.inputs, (a, b, c)):
            pon(entrada, v)
        return n.outputs[0]

    def rgba(c):
        return (c[0], c[1], c[2], 1.0)

    def mezcla(f, a, b):
        n = N.new("ShaderNodeMix")
        n.data_type = "RGBA"
        pon(n.inputs[0], f)
        pon(n.inputs[6], a if isinstance(a, bpy.types.NodeSocket) else rgba(a))
        pon(n.inputs[7], b if isinstance(b, bpy.types.NodeSocket) else rgba(b))
        return n.outputs[2]

    def ruido(vector, escala, detalle=3.0):
        n = N.new("ShaderNodeTexNoise")
        L.new(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = escala
        n.inputs["Detail"].default_value = detalle
        return n.outputs[0]

    def rampa(v, a, b):
        n = N.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        pon(n.inputs[0], v)
        n.inputs[1].default_value, n.inputs[2].default_value = a, b
        return n.outputs[0]

    def atributo(nombre):
        n = N.new("ShaderNodeAttribute")
        n.attribute_name = nombre
        return n.outputs["Fac"]

    def entre(v, a, b):
        return mate("MULTIPLY", mate("GREATER_THAN", v, a), mate("LESS_THAN", v, b))

    def y_(*fs):
        r = fs[0]
        for f in fs[1:]:
            r = mate("MULTIPLY", r, f)
        return r

    def o_(*fs):
        r = fs[0]
        for f in fs[1:]:
            r = mate("MAXIMUM", r, f)
        return r

    u, v = atributo("fu"), atributo("fv")
    pos = N.new("ShaderNodeNewGeometry").outputs["Position"]
    xyz = N.new("ShaderNodeSeparateXYZ")
    L.new(pos, xyz.inputs[0])
    x, y, z = xyz.outputs
    ang = mate("ARCTAN2", y, x)
    negro = (0.0, 0.0, 0.0)
    emite, metal, rug, altura = negro, 0.0, 0.6, 0.0
    mugre = ruido(pos, 9.0, 4.0)
    grano = ruido(pos, 60.0, 2.0)
    salto = mate("GREATER_THAN", ruido(pos, 22.0, 3.0), DESCONCHADO)     # pintura saltada

    if mat.name == "Chasis":
        junta = mate("LESS_THAN", mate("FRACT", mate("MULTIPLY", ang, JUNTAS / (2 * pi))), 0.035)
        base = mezcla(mate("MULTIPLY", rampa(mugre, 0.35, 0.75), mate("MULTIPLY_ADD", grano, 0.5, 0.5)), HIERRO, HIERRO_CLARO)
        base = mezcla(mate("MULTIPLY", junta, 0.85), base, negro)
        metal, rug = 0.35, 0.62
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, 0.2), junta)
    elif mat.name == "Nucleo":
        # cada cara de la torre: p = a traves (-1..1 en el panel), q = a lo alto (-1..1 en el panel)
        cara = mate("SUBTRACT", mate("FRACT", mate("ADD", mate("MULTIPLY", mate("SUBTRACT", ang, pi / 2), PATAS / (2 * pi)), 0.5)), 0.5)
        p = mate("MULTIPLY", cara, 2.6)
        t = mate("DIVIDE", mate("SUBTRACT", z, TORRE[0][1]), TORRE[-1][1] - TORRE[0][1])
        q = mate("DIVIDE", mate("SUBTRACT", t, 0.56), 0.30)
        ap, aq = mate("ABSOLUTE", p), mate("ABSOLUTE", q)
        dentro = y_(mate("LESS_THAN", ap, 0.80), mate("LESS_THAN", aq, 1.0))
        aspa = y_(dentro, mate("LESS_THAN", mate("MINIMUM", mate("ABSOLUTE", mate("SUBTRACT", mate("MULTIPLY", p, 1.25), q)),
                                                 mate("ABSOLUTE", mate("ADD", mate("MULTIPLY", p, 1.25), q))), 0.14))
        marco = y_(mate("GREATER_THAN", ap, 0.86), mate("LESS_THAN", aq, 1.25))
        rejilla = y_(dentro, mate("LESS_THAN", mate("FRACT", mate("MULTIPLY", z, 90.0)), 0.5))
        piloto = y_(entre(t, 0.07, 0.17), mate("LESS_THAN", ap, 0.42),
                    mate("LESS_THAN", mate("FRACT", mate("MULTIPLY_ADD", p, 3.6, 0.5)), 0.55))
        base = mezcla(mate("MULTIPLY_ADD", grano, 0.5, 0.25), HIERRO, HIERRO_CLARO)
        base = mezcla(mate("MULTIPLY", rejilla, 0.7), base, negro)
        base = mezcla(aspa, base, HIERRO_CLARO)
        base = mezcla(marco, base, GRANATE)
        base = mezcla(piloto, base, negro)
        emite = mezcla(mate("MULTIPLY", piloto, PILOTOS_LUZ), negro, LUZ)
        metal, rug = 0.35, 0.60
        altura = mate("ADD", mate("MULTIPLY", aspa, 0.8), mate("MULTIPLY", marco, 0.6))
    elif mat.name in ("Blindaje", "Pua", "Rojo"):
        if mat.name == "Blindaje":
            franja = o_(*[entre(u, a, b) for a, b in FRANJAS])
            canto = o_(mate("GREATER_THAN", mate("ABSOLUTE", v), 0.86), mate("LESS_THAN", u, 0.05), mate("GREATER_THAN", u, 0.95))
            rejilla = y_(entre(u, 0.16, 0.30), entre(v, 0.20, 0.70), mate("LESS_THAN", mate("FRACT", mate("MULTIPLY", u, 45.0)), 0.5))
        elif mat.name == "Pua":
            franja = mate("GREATER_THAN", u, 0.30)
            canto = mate("GREATER_THAN", u, 0.93)
            rejilla = 0.0
        else:
            franja, canto, rejilla = 1.0, 0.0, 0.0
        pintura = mezcla(rampa(mugre, 0.30, 0.80), MARFIL_SUCIO, MARFIL)
        base = mezcla(franja, pintura, mezcla(rampa(mugre, 0.3, 0.8), [c * 0.6 for c in GRANATE], GRANATE))
        # la pintura salta mas cerca de los cantos
        saltada = o_(y_(salto, mate("MULTIPLY_ADD", canto, 0.0, 1.0)), y_(canto, mate("GREATER_THAN", ruido(pos, 30.0), 0.50)))
        base = mezcla(saltada, base, HIERRO_CLARO)
        base = mezcla(rejilla, base, HIERRO)
        metal = mate("MULTIPLY", saltada, 0.5)
        rug = 0.62
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, 0.15), mate("ADD", saltada, rejilla))
    elif mat.name == "Luz":
        # reactor: hexagonos concentricos (metrica hexagonal sobre x, y). La ranura cae fuera de su radio
        ax, ay = mate("ABSOLUTE", x), mate("ABSOLUTE", y)
        hexa = mate("DIVIDE", mate("MAXIMUM", ax, mate("ADD", mate("MULTIPLY", ax, 0.5), mate("MULTIPLY", ay, 0.866))), REACTOR[0][0] * 0.866)
        anillo = mate("LESS_THAN", mate("FRACT", mate("MULTIPLY", hexa, REACTOR_ANILLOS)), 0.62)
        fuerza = mate("MULTIPLY", mate("MULTIPLY_ADD", anillo, 0.55, 0.45), mate("MULTIPLY_ADD", mate("MINIMUM", hexa, 1.0), -0.35, 1.0))
        es_reactor = mate("GREATER_THAN", z, 0.5)
        fuerza = mate("ADD", mate("MULTIPLY", es_reactor, mate("MULTIPLY", fuerza, REACTOR_LUZ)),
                      mate("MULTIPLY", mate("SUBTRACT", 1.0, es_reactor), RANURA_LUZ))
        base = (0.06, 0.008, 0.004)         # apagado donde emite: la luz la pone la emision, no el sol
        emite = mezcla(fuerza, negro, LUZ)
        rug = 0.3
    else:   # Acero: rotulas y pistones
        pulido = mate("GREATER_THAN", u, 0.555)
        base = mezcla(mate("MULTIPLY_ADD", grano, 0.5, 0.25), HIERRO, HIERRO_CLARO)
        base = mezcla(mate("MULTIPLY", pulido, mate("LESS_THAN", mate("ABSOLUTE", v), 2.0)), base, ACERO_PULIDO)
        metal, rug = 0.5, 0.45
        altura = mate("MULTIPLY", grano, 0.2)

    mr = N.new("ShaderNodeCombineColor")
    mr.inputs[0].default_value = 1.0
    pon(mr.inputs[1], rug)
    pon(mr.inputs[2], metal)
    relieve = N.new("ShaderNodeBump")
    relieve.inputs["Strength"].default_value = 1.0
    relieve.inputs["Distance"].default_value = RELIEVE
    pon(relieve.inputs["Height"], altura)
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    L.new(relieve.outputs[0], bsdf.inputs["Normal"])
    emision = N.new("ShaderNodeEmission")
    salida = N.new("ShaderNodeOutputMaterial")
    imagen = N.new("ShaderNodeTexImage")
    N.active = imagen
    return {"base_color": base, "metallic_roughness": mr.outputs[0], "emissive": emite,
            "_emision": emision, "_bsdf": bsdf, "_salida": salida, "_imagen": imagen,
            "_links": L, "_rgba": rgba}


def texturizar(ob, salida):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = TEX_MUESTRAS
    sc.cycles.use_denoising = False
    for o in bpy.data.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=radians(66.0), island_margin=0.0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="ANY", margin=TEX_ISLA, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")

    arboles = [_arbol(m) for m in ob.data.materials]
    imagenes = {}
    for pase, tipo, espacio, relleno in (
            ("base_color", "EMIT", "sRGB", (0.04, 0.04, 0.04, 1.0)),
            ("metallic_roughness", "EMIT", "Non-Color", (1.0, 0.4, 0.0, 1.0)),
            ("emissive", "EMIT", "sRGB", (0.0, 0.0, 0.0, 1.0)),
            ("normal", "NORMAL", "Non-Color", (0.5, 0.5, 1.0, 1.0))):
        img = bpy.data.images.new(pase, TEX_LADO, TEX_LADO, alpha=False)
        img.generated_color = relleno
        img.colorspace_settings.name = espacio
        imagenes[pase] = img
        for a in arboles:
            L = a["_links"]
            a["_imagen"].image = img
            if tipo == "NORMAL":
                L.new(a["_bsdf"].outputs[0], a["_salida"].inputs[0])
                continue
            entrada = a["_emision"].inputs[0]
            for viejo in list(entrada.links):
                L.remove(viejo)
            if isinstance(a[pase], bpy.types.NodeSocket):
                L.new(a[pase], entrada)
            else:
                entrada.default_value = a["_rgba"](a[pase])
            L.new(a["_emision"].outputs[0], a["_salida"].inputs[0])
        if tipo == "NORMAL":
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=TEX_MARGEN, use_clear=False)
        else:
            bpy.ops.object.bake(type="EMIT", margin=TEX_MARGEN, use_clear=False)
        # el exportador glTF nombra la imagen por su ARCHIVO y Godot la extrae como <glb>_<archivo>
        img.filepath_raw = os.path.join(salida, "texturas", "%s.png" % pase)
        img.file_format = "PNG"
        os.makedirs(os.path.dirname(img.filepath_raw), exist_ok=True)
        img.save()
        print("horneado", pase)

    final = bpy.data.materials.new("Bastion")
    final.use_nodes = True
    N, L = final.node_tree.nodes, final.node_tree.links
    bsdf = N["Principled BSDF"]

    def mapa(pase):
        n = N.new("ShaderNodeTexImage")
        n.image = imagenes[pase]
        return n

    L.new(mapa("base_color").outputs[0], bsdf.inputs["Base Color"])
    separar = N.new("ShaderNodeSeparateColor")
    L.new(mapa("metallic_roughness").outputs[0], separar.inputs[0])
    L.new(separar.outputs[1], bsdf.inputs["Roughness"])
    L.new(separar.outputs[2], bsdf.inputs["Metallic"])
    normal = N.new("ShaderNodeNormalMap")
    L.new(mapa("normal").outputs[0], normal.inputs["Color"])
    L.new(normal.outputs[0], bsdf.inputs["Normal"])
    L.new(mapa("emissive").outputs[0], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    for p in ob.data.polygons:
        p.material_index = 0
    ob.data.materials.clear()
    ob.data.materials.append(final)


# ----------------------------------------------------------------- renders
def camara(nombre, pos, adelante, arriba, orto=None, lente=50.0):
    cam = bpy.data.cameras.new(nombre)
    if orto:
        cam.type = "ORTHO"
        cam.ortho_scale = orto
    else:
        cam.lens = lente
    ob = bpy.data.objects.new(nombre, cam)
    f = Vector(adelante).normalized()
    r = f.cross(Vector(arriba)).normalized()
    u = r.cross(f)
    m = Matrix((r, u, -f)).transposed().to_4x4()
    m.translation = Vector(pos)
    ob.matrix_world = m
    bpy.context.scene.collection.objects.link(ob)
    return ob


def renderizar(carpeta):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"          # EEVEE se cae en --background sin GPU a mano
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("Mundo")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.80, 0.79, 0.77, 1.0)
    bg.inputs[1].default_value = 0.6
    sc.world = w
    for nombre, rot, fuerza in (("Sol", (50, 0, 150), 2.2), ("Relleno", (60, 0, -40), 0.6)):
        luz = bpy.data.lights.new(nombre, "SUN")
        luz.energy = fuerza
        o = bpy.data.objects.new(nombre, luz)
        o.rotation_euler = [radians(g) for g in rot]
        sc.collection.objects.link(o)
    os.makedirs(carpeta, exist_ok=True)
    c = Vector((0, 0, 0))
    p34 = Vector((2.1, 3.1, 3.0))
    for nombre, cam, (rx, ry) in (
            ("tres-cuartos", camara("C34", p34, c - p34, (0, 0, 1), lente=50.0), (1200, 900)),
            ("superior", camara("CSup", (0, 0, 5), (0, 0, -1), (0, 1, 0), orto=2.3), (800, 800)),
            ("inferior", camara("CInf", (0, 0, -5), (0, 0, 1), (0, 1, 0), orto=2.3), (800, 800)),
            ("lateral", camara("CLat", (5, 0, 0), (-1, 0, 0), (0, 0, 1), orto=2.3), (1000, 600)),
            ("frontal", camara("CFro", (0, 5, 0), (0, -1, 0), (0, 0, 1), orto=2.3), (1000, 600))):
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = rx, ry
        sc.render.filepath = os.path.join(carpeta, nombre + ".png")
        bpy.ops.render.render(write_still=True)


# ----------------------------------------------------------------- principal
def main():
    salida = os.path.abspath(sys.argv[sys.argv.index("--") + 1])   # relativa = sitio fantasma en Blender
    os.makedirs(salida, exist_ok=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    ob = construir()
    me = ob.data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    caja = [max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)]
    reporte = "triangulos %d\ncaja       X %.3f  Y %.3f  Z %.3f\n" % (tris, *caja)
    if not SIN_TEXTURA:
        texturizar(ob, salida)
        for nombre in ("fu", "fv", "borde", "tono"):    # si salen como COLOR_0, Godot tine el albedo con ellos
            me.attributes.remove(me.attributes[nombre])
        # el pivote va al centro de la caja (el giro del cliente es sobre el origen); se mueve
        # DESPUES de hornear
        centro = Vector([(max(v.co[i] for v in me.vertices) + min(v.co[i] for v in me.vertices)) / 2
                         for i in range(3)])
        for v in me.vertices:
            v.co -= centro
        for o in bpy.data.objects:
            o.select_set(o is ob)
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "bastion-10-juego.glb"),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=92)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
