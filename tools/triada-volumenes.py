"""Triada-13: NPC mixto de simetria triple. Un cuerpo de piel verde con un ojo arriba, tentaculos colgando
y un pico, y tres brazos a 120 grados que acaban en acople de hierro, marco triangular hueco y dos
canones. Construido por codigo.

Uso:
    blender --background --factory-startup --python tools/triada-volumenes.py -- <carpeta de salida>

    SIN_TEXTURA=1   solo la forma: materiales planos y renders (rapido, para afinar la silueta)

Deja en la carpeta: triada-13-juego.glb (el asset del cliente), texturas/, renders/, reporte.txt.

Ejes: un brazo hacia +Y (la proa), alto en Z, simetria en X. Unidad = del eje del ojo a la boca de los
canones (radio 1). El pivote va al centro de la caja, como pide el contrato; por la simetria triple
ese centro NO es el ojo (ver PIVOTE_EN_OJO). Las medidas salen de concepto/geometria.webp.

Primitivas:
    cuerpo()   anillos horizontales con el radio modulado por el angulo (lobulos y bultos): cuerpo, ojo, parpado
    barrido()  una seccion redonda llevada por una curva: brazos, acoples, canones, tentaculos, pico, puas
    marco()    un contorno hueco con grosor: el marco triangular de cada brazo
"""
import bpy
import bmesh
import os
import sys
from math import cos, pi, radians, sin
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"

# ----------------------------------------------------------------- diales de forma
BRAZOS = (90.0, 210.0, 330.0)       # grados (90 = +Y, la proa)
CUERPO = [(-0.160, 0.050), (-0.130, 0.160), (-0.060, 0.270), (0.020, 0.310), (0.100, 0.290), (0.160, 0.240),
          (0.200, 0.190)]           # (z, radio)
CUERPO_LADOS = 18
LOBULO = 0.10                       # cuanto engorda el cuerpo hacia cada brazo
BULTO = 0.05                        # bultos de la piel (ondulacion del radio)
OJO = [(0.190, 0.180), (0.245, 0.168), (0.295, 0.130), (0.325, 0.075), (0.338, 0.020)]
PARPADO = [(0.170, 0.235), (0.215, 0.235), (0.245, 0.205), (0.200, 0.172)]
OJO_LADOS = 12
PUAS = 9                            # puas de la piel alrededor del ojo
PUA = (0.265, 0.105, 0.062, 0.060)  # radio al eje, z de la raiz, largo, grosor de la raiz
PUA_SUBE = 0.8                      # cuanto apunta hacia arriba (0 = horizontal)
# brazo: (distancia al eje, radio de la seccion)
BRAZO = [(0.160, 0.140), (0.270, 0.120), (0.360, 0.095), (0.420, 0.082), (0.470, 0.088)]
BRAZO_LADOS = 8
ACOPLE = [(0.452, 0.086), (0.455, 0.106), (0.480, 0.106), (0.483, 0.090), (0.487, 0.090), (0.490, 0.120),
          (0.522, 0.120), (0.525, 0.090)]       # dos aros de hierro
ACOPLE_LADOS = 10
# marco triangular: contorno de fuera y hueco de dentro (distancia al eje, medio ancho); mismos puntos
MARCO_FUERA = [(0.520, 0.075), (0.790, 0.185), (0.840, 0.150)]
MARCO_DENTRO = [(0.605, 0.030), (0.750, 0.098), (0.772, 0.085)]
MARCO_GROSOR = 0.055                # medio grosor
# remaches del marco: (distancia al eje, desvio lateral); los de desvio > 0 se reflejan
MARCO_REMACHES = [(0.565, 0.050), (0.775, 0.142), (0.812, 0.000)]
CANON = (0.800, 1.000, 0.048, 0.034)    # desde, hasta, separacion del eje del brazo, radio
CANON_LADOS = 8
TENTACULOS = 12
TENTACULO = (0.120, -0.080, 0.056, 0.016)   # radio al eje y z de la raiz, grosor de raiz y de punta
TENTACULO_FIN = ((0.620, -0.220), (0.450, -0.420))  # (radio al eje, z) de la punta: se alternan largo y corto
TENTACULO_ONDA = 0.32               # radianes que serpentea a cada lado (una S entera de la raiz a la punta)
TENTACULO_TRAMOS = 10
PICO = [(0.0, -0.215, 0.040), (0.0, -0.290, -0.020), (0.0, -0.345, -0.130)]
PICO_RADIO = (0.095, 0.060, 0.008)
# False = pivote en el centro de la caja (lo que acepta validar-modelo.py): el ojo queda 0.21 a proa del
# pivote y al girar se desplaza. True = pivote en el eje del ojo: gira sobre el ojo, pero el validador lo
# RECHAZA (pivote desviado el 11.8 %), porque la caja de tres brazos no esta centrada en el.
PIVOTE_EN_OJO = False

M_PIEL, M_OJO, M_HIERRO, M_CANON = range(4)


# ----------------------------------------------------------------- primitivas
def loft(bm, C, mat, anillos):
    """anillos: listas de (punto, fu, fv) con el mismo numero de esquinas. Cierra los dos extremos."""
    filas = []
    for anillo in anillos:
        fila = []
        for p, fu, fv in anillo:
            vt = bm.verts.new(p)
            vt[C["fu"]], vt[C["fv"]], vt[C["borde"]], vt[C["tono"]] = fu, fv, 0.0, 0.0
            fila.append(vt)
        filas.append(fila)
    n = len(filas[0])
    for j in range(len(filas) - 1):
        for i in range(n):
            i2 = (i + 1) % n
            bm.faces.new((filas[j][i], filas[j][i2], filas[j + 1][i2], filas[j + 1][i])).material_index = mat
    bm.faces.new(filas[0][::-1]).material_index = mat
    bm.faces.new(filas[-1]).material_index = mat


def cuerpo(bm, C, mat, perfil, lados, lobulo=0.0, bulto=0.0):
    """Anillos horizontales (z, radio). El radio engorda hacia los brazos (lobulo) y ondula (bulto)."""
    n = len(perfil) - 1
    anillos = []
    for j, (z, r) in enumerate(perfil):
        fila = []
        for i in range(lados):
            a = 2 * pi * i / lados
            rr = r * (1.0 + lobulo * cos(3 * (a - pi / 2)) + bulto * sin(7 * a + 9 * z))
            fila.append((Vector((rr * cos(a), rr * sin(a), z)), i / lados, j / n))
        anillos.append(fila)
    loft(bm, C, mat, anillos)


def barrido(bm, C, mat, puntos, radios, lados, arriba=(0.0, 0.0, 1.0)):
    """Seccion redonda llevada por una poligonal. fu = vuelta, fv = avance (0 raiz, 1 punta)."""
    pts = [Vector(p) for p in puntos]
    n = len(pts)
    N = Vector(arriba)
    anillos = []
    for j, p in enumerate(pts):
        T = (pts[min(j + 1, n - 1)] - pts[max(j - 1, 0)]).normalized()
        N = N - T * N.dot(T)
        if N.length < 1e-4:                 # la referencia cayo paralela a la curva: se toma otra
            N = T.orthogonal()
        N.normalize()
        B = T.cross(N)
        anillos.append([(p + (N * cos(2 * pi * i / lados) + B * sin(2 * pi * i / lados)) * radios[j],
                         i / lados, j / (n - 1)) for i in range(lados)])
    loft(bm, C, mat, anillos)


def marco(bm, C, mat, U, W, fuera, dentro, grosor):
    """Contorno hueco con grosor. fuera/dentro: mitad derecha del contorno (d, w); se refleja en w.
    fu = 0 en el contorno de fuera y 1 en el de dentro (cruza cada liston del marco)."""
    def vuelta(mitad):
        return [(d, w) for d, w in mitad] + [(d, -w) for d, w in mitad[::-1]]
    Z = Vector((0.0, 0.0, 1.0))
    capas = {}
    for nombre, contorno in (("f", vuelta(fuera)), ("d", vuelta(dentro))):
        for s in (1, -1):
            fila = []
            for d, w in contorno:
                vt = bm.verts.new(U * d + W * w + Z * (s * grosor))
                vt[C["fu"]], vt[C["fv"]] = (0.0 if nombre == "f" else 1.0), 0.0
                vt[C["borde"]], vt[C["tono"]] = 1.0, 0.0      # borde = 1: es el marco (el acople lleva 0)
                fila.append(vt)
            capas[nombre, s] = fila
    n = len(capas["f", 1])
    for i in range(n):
        i2 = (i + 1) % n
        for a, b in ((("f", 1), ("d", 1)), (("d", -1), ("f", -1)), (("f", -1), ("f", 1)), (("d", 1), ("d", -1))):
            bm.faces.new((capas[a][i], capas[a][i2], capas[b][i2], capas[b][i])).material_index = mat


def bezier(p, n):
    p0, p1, p2, p3 = [Vector(q) for q in p]
    return [p0 * (1 - t) ** 3 + p1 * 3 * t * (1 - t) ** 2 + p2 * 3 * t * t * (1 - t) + p3 * t ** 3
            for t in [k / n for k in range(n + 1)]]


def construir():
    bm = bmesh.new()
    # atributos para la pintura (se borran antes de exportar)
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv", "borde", "tono")}
    cuerpo(bm, C, M_PIEL, CUERPO, CUERPO_LADOS, LOBULO, BULTO)
    cuerpo(bm, C, M_OJO, OJO, OJO_LADOS)
    cuerpo(bm, C, M_PIEL, PARPADO, OJO_LADOS)
    pr, pz, largo, grosor = PUA
    for k in range(PUAS):
        a = 2 * pi * (k + 0.5) / PUAS
        d = Vector((cos(a), sin(a), PUA_SUBE)).normalized()
        p0 = Vector((pr * cos(a), pr * sin(a), pz))
        barrido(bm, C, M_PIEL, [p0, p0 + d * largo * 0.5, p0 + d * largo], [grosor, grosor * 0.72, grosor * 0.30], 5)
    barrido(bm, C, M_PIEL, PICO, PICO_RADIO, 6, arriba=(1.0, 0.0, 0.0))
    r0, z0, g0, g1 = TENTACULO
    for k in range(TENTACULOS):
        a0 = 2 * pi * (k + 0.5) / TENTACULOS     # con 12, ninguno cae debajo de un brazo
        r1, z1 = TENTACULO_FIN[k % 2]
        onda = TENTACULO_ONDA * (1 if k % 2 else -1)
        curva = []
        for j in range(TENTACULO_TRAMOS + 1):
            t = j / TENTACULO_TRAMOS
            r = r0 + (r1 - r0) * t ** 0.8
            a = a0 + onda * sin(2 * pi * t) * (0.35 + 0.65 * t)
            curva.append((r * cos(a), r * sin(a), z0 + (z1 - z0) * t ** 1.3))
        barrido(bm, C, M_PIEL, curva,
                [g0 + (g1 - g0) * (j / TENTACULO_TRAMOS) for j in range(TENTACULO_TRAMOS + 1)], 5,
                arriba=(cos(a0), sin(a0), 0.0))
    for g in BRAZOS:
        a = radians(g)
        U, W = Vector((cos(a), sin(a), 0.0)), Vector((-sin(a), cos(a), 0.0))
        barrido(bm, C, M_PIEL, [U * d for d, _ in BRAZO], [r for _, r in BRAZO], BRAZO_LADOS)
        barrido(bm, C, M_HIERRO, [U * d for d, _ in ACOPLE], [r for _, r in ACOPLE], ACOPLE_LADOS)
        marco(bm, C, M_HIERRO, U, W, MARCO_FUERA, MARCO_DENTRO, MARCO_GROSOR)
        d0, d1, sep, radio = CANON
        for s in (1, -1):
            barrido(bm, C, M_CANON, [U * d0 + W * (s * sep), U * d1 + W * (s * sep)], [radio, radio], CANON_LADOS)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("Triada")
    bm.to_mesh(me)
    bm.free()
    for nombre, color, metal, rugoso in (("Piel", (0.03, 0.20, 0.03), 0.0, 0.35),
                                         ("Ojo", (0.90, 0.35, 0.02), 0.0, 0.15),
                                         ("Hierro", (0.05, 0.05, 0.05), 0.8, 0.45),
                                         ("Canon", (0.25, 0.26, 0.27), 0.9, 0.30)):
        m = bpy.data.materials.new(nombre)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rugoso
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=radians(46.0))
    ob = bpy.data.objects.new("Triada", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------- texturas
# Los colores se calibran en el BESTIARIO: el sol del juego es calido y le suma rojo a todo.
TEX_LADO = 1024
TEX_MUESTRAS = 8
TEX_MARGEN = 3
TEX_ISLA = 0.004
RELIEVE = 0.008

PIEL_SOMBRA = (0.004, 0.035, 0.008)     # el fondo entre escamas
PIEL = (0.018, 0.150, 0.022)            # la escama
PIEL_CLARA = (0.110, 0.300, 0.020)      # el lomo de la escama: verde lima
MOTA = (0.550, 0.600, 0.020)            # las motas amarillas
MOTA_LUZ = (0.300, 0.420, 0.000)        # y lo que emiten
ESCAMAS = 26.0              # escamas por unidad
MOTAS = 0.90                # umbral: mas alto = menos motas
MOTA_RADIO = 0.30           # tamano de la mota dentro de su escama (0..1)
IRIS_CENTRO = (0.800, 0.330, 0.010)     # el ojo: del naranja amarillo del centro...
IRIS_BORDE = (0.300, 0.050, 0.000)      # ...al rojizo del borde
IRIS_LUZ = (1.000, 0.110, 0.000)        # lo que emite (con mas verde, el pico del pulso lo vuelve amarillo)
IRIS_APAGA = 0.30           # cuanto queda del color base del iris (emite: el base va oscuro)
PUPILA = (0.030, 0.150)     # medio ancho y medio largo de la rendija (va a lo largo de Y)
HIERRO_SOMBRA = (0.010, 0.010, 0.012)   # acoples y marcos
HIERRO = (0.045, 0.043, 0.042)
BRONCE = (0.150, 0.095, 0.045)          # el roce de los cantos
ACERO_SOMBRA = (0.090, 0.100, 0.110)    # canones
ACERO = (0.260, 0.280, 0.300)
REBAJE = (0.26, 0.74)       # el panel hundido de cada liston del marco (fraccion de su ancho, de fuera a dentro)
LISTON_CLARO = 0.45         # cuanto bronce se mezcla en el canto alto que rodea el rebaje
REBAJE_TONO = 0.45          # cuanto queda del color en el rebaje
REMACHE_RADIO = 0.017       # en unidades del modelo (menos de ~0.012 no llega al juego)
REMACHE_COLOR = (0.300, 0.200, 0.090)
ROCE = 0.66                 # umbral del ruido: menos = mas bronce a la vista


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

    def y_(*fs):
        r = fs[0]
        for f in fs[1:]:
            r = mate("MULTIPLY", r, f)
        return r

    def no(f):
        return mate("SUBTRACT", 1.0, f)

    u, v, borde = atributo("fu"), atributo("fv"), atributo("borde")
    geo = N.new("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    xyz = N.new("ShaderNodeSeparateXYZ")
    L.new(pos, xyz.inputs[0])
    x, y, z = xyz.outputs
    nxyz = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["True Normal"], nxyz.inputs[0])
    nz = nxyz.outputs[2]
    negro = (0.0, 0.0, 0.0)
    emite, metal, rug, altura = negro, 0.0, 0.5, 0.0
    mugre = rampa(ruido(pos, 6.0, 4.0), 0.30, 0.80)
    grano = ruido(pos, 70.0, 2.0)

    if mat.name == "Piel":
        celdas = N.new("ShaderNodeTexVoronoi")
        L.new(pos, celdas.inputs["Vector"])
        celdas.inputs["Scale"].default_value = ESCAMAS
        dist = celdas.outputs["Distance"]
        azar = N.new("ShaderNodeSeparateColor")
        L.new(celdas.outputs["Color"], azar.inputs[0])
        lomo = no(rampa(dist, 0.05, 0.55))                  # 1 en el centro de la escama, 0 en su borde
        base = mezcla(lomo, PIEL_SOMBRA, mezcla(mugre, PIEL, PIEL_CLARA))
        mota = y_(mate("GREATER_THAN", azar.outputs[0], MOTAS), mate("LESS_THAN", dist, MOTA_RADIO))
        base = mezcla(mota, base, MOTA)
        emite = mezcla(mota, negro, MOTA_LUZ)
        rug = 0.32
        altura = lomo
    elif mat.name == "Ojo":
        rad = mate("SQRT", mate("ADD", mate("MULTIPLY", x, x), mate("MULTIPLY", y, y)))
        yl = mate("DIVIDE", y, PUPILA[1])
        pupila = mate("LESS_THAN", mate("ABSOLUTE", x),
                      mate("MULTIPLY", mate("SUBTRACT", 1.0, mate("MULTIPLY", yl, yl)), PUPILA[0]))
        veta = mate("MULTIPLY_ADD", ruido(pos, 34.0, 3.0), 0.7, 0.45)
        iris = mezcla(rampa(rad, 0.03, 0.17), IRIS_CENTRO, IRIS_BORDE)
        base = mezcla(pupila, mezcla(1.0 - IRIS_APAGA, iris, negro), negro)
        luz = mezcla(rampa(rad, 0.06, 0.18), IRIS_LUZ, [c * 0.45 for c in IRIS_LUZ])
        emite = mezcla(pupila, mezcla(mate("SUBTRACT", 1.0, veta, tope=True), luz, negro), negro)
        rug = 0.12
    elif mat.name == "Hierro":
        roce = mate("GREATER_THAN", ruido(pos, 22.0, 3.0), ROCE)
        base = mezcla(mate("MULTIPLY", mugre, mate("MULTIPLY_ADD", grano, 0.5, 0.5)), HIERRO_SOMBRA, HIERRO)
        base = mezcla(roce, base, BRONCE)
        # las caras de arriba y de abajo del marco: panel hundido y remaches
        cara = y_(mate("GREATER_THAN", borde, 0.99), mate("GREATER_THAN", mate("ABSOLUTE", nz), 0.9))
        d2 = 1.0
        for g in BRAZOS:
            a = radians(g)
            for d, w in MARCO_REMACHES:
                for s in ((1, -1) if w else (1,)):
                    px, py = d * cos(a) - s * w * sin(a), d * sin(a) + s * w * cos(a)
                    dx, dy = mate("SUBTRACT", x, px), mate("SUBTRACT", y, py)
                    d2 = mate("MINIMUM", d2, mate("ADD", mate("MULTIPLY", dx, dx), mate("MULTIPLY", dy, dy)))
        remache = y_(cara, mate("LESS_THAN", d2, REMACHE_RADIO ** 2))
        rebaje = y_(cara, mate("GREATER_THAN", u, REBAJE[0]), mate("LESS_THAN", u, REBAJE[1]), no(remache))
        liston = y_(cara, no(rebaje), no(remache))           # el canto que queda alto, mas claro
        base = mezcla(mate("MULTIPLY", liston, LISTON_CLARO), base, BRONCE)
        base = mezcla(rebaje, base, [c * REBAJE_TONO for c in HIERRO_SOMBRA])
        base = mezcla(remache, base, REMACHE_COLOR)
        metal, rug = 0.8, 0.45
        altura = mate("ADD", mate("SUBTRACT", mate("MULTIPLY", grano, 0.4), rebaje), remache)
    else:   # Canon: acero cepillado; la tapa de la punta es la boca, negra
        boca = mate("GREATER_THAN", v, 0.995)
        base = mezcla(boca, mezcla(mate("MULTIPLY_ADD", grano, 0.5, 0.25), ACERO_SOMBRA, ACERO), negro)
        metal, rug = 0.9, 0.3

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
            ("base_color", "EMIT", "sRGB", (0.03, 0.05, 0.03, 1.0)),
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

    final = bpy.data.materials.new("Triada")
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
        if PIVOTE_EN_OJO:
            centro.x = centro.y = 0.0
        for v in me.vertices:
            v.co -= centro
        for o in bpy.data.objects:
            o.select_set(o is ob)
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "triada-13-juego.glb"),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=92)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
