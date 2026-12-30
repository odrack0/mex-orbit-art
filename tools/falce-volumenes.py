"""Falce-09: NPC organico de simetria bilateral (cabeza de rapaz, placas en pluma, dos alas caladas,
cola de puas y cuatro patas segmentadas), construido por codigo.

Uso:
    blender --background --factory-startup --python tools/falce-volumenes.py -- <carpeta de salida>

    SIN_TEXTURA=1   solo la forma: materiales planos y renders (rapido, para afinar la silueta)

Deja en la carpeta: falce-09-juego.glb (el asset del cliente), texturas/, renders/, reporte.txt.

Ejes (contrato de normalize-model.py): pico hacia +Y, alto en Z, simetria en X. Unidad = medio largo
(del pico, y = +1, a la punta de las alas, y = -1). Las medidas salen de concepto/geometria.webp.

La forma NO esta esculpida. Son tres primitivas y una lista de piezas:
    hoja()  lamina en lenteja a lo largo de una curva de Bezier, con quilla: placas, crestas, aletas
    tubo()  seccion eliptica barrida por una curva, con radio en diente de sierra: cuerpo, cabeza,
            cola de puas y patas segmentadas
    ala()   lamina calada: a cada paso de la curva la seccion se parte en dos tiras que rodean el ovalo
Solo se describe el lado derecho (x > 0); el izquierdo es el espejo.
"""
import bpy
import bmesh
import os
import sys
from math import cos, pi, radians, sin, sqrt
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"

# ----------------------------------------------------------------- diales de forma
# Cada curva son puntos de control de Bezier (x, y, z) del lado derecho.
CABEZA = [(0, 0.55, 0.02), (0, 0.86, 0.06), (0, 1.03, 0.01), (0, 0.985, -0.20)]   # acaba en el gancho del pico
CABEZA_RADIO = (0.100, 0.085)       # medio ancho y medio alto donde nace
CUERPO = [(0, 0.64, 0.00), (0, 0.20, 0.02), (0, -0.28, 0.02)]
CUERPO_RADIO = (0.145, 0.090)
COLA = [(0, -0.18, 0.02), (0, -0.60, 0.03), (0, -0.98, 0.07)]
COLA_RADIO = (0.050, 0.034)
COLA_PUAS = 11                      # segmentos de la cola; cada uno acaba en pua
COLA_PUA = 0.95                     # cuanto ensancha la pua (fraccion del radio)

# placas del lomo, sobre el eje: (cuantas, y de la primera, paso, largo, ancho de la primera, lo que crece)
LOMO = (6, 0.90, 0.17, 0.40, 0.095, 0.017)
LOMO_ALZA = 0.07                    # lo que sube la punta de atras de cada placa: se montan como tejas

# hojas: (material, curva, medio ancho, hacia donde se abre el ancho, quilla)
#   material: 0 placa, 1 ala, 2 aleta, 3 luz
HOJAS = [
    (0, [(0.06, 0.62, 0.05), (0.28, 0.42, 0.08), (0.44, 0.12, 0.05)], 0.068, (1, 0, 0.20), 0.35),
    (0, [(0.05, 0.60, 0.06), (0.27, 0.34, 0.11), (0.41, 0.00, 0.09)], 0.080, (1, 0, 0.25), 0.35),
    (0, [(0.04, 0.56, 0.07), (0.20, 0.22, 0.16), (0.30, -0.10, 0.14)], 0.110, (1, 0, 0.25), 0.35),
    (0, [(0.05, 0.42, 0.08), (0.25, 0.08, 0.20), (0.36, -0.28, 0.16)], 0.125, (1, 0, 0.30), 0.35),
    (0, [(0.05, 0.27, 0.09), (0.18, -0.10, 0.23), (0.24, -0.46, 0.20)], 0.115, (1, 0, 0.30), 0.35),
    (0, [(0.03, 0.12, 0.10), (0.09, -0.22, 0.21), (0.11, -0.58, 0.15)], 0.085, (1, 0, 0.20), 0.40),
    # cresta: hojas que suben hacia atras desde la cabeza y el lomo (la vista lateral de la lamina)
    (0, [(0.03, 0.82, 0.06), (0.06, 0.64, 0.21), (0.08, 0.46, 0.29)], 0.050, (1, 0, 0.70), 0.40),
    (0, [(0.03, 0.74, 0.07), (0.08, 0.50, 0.29), (0.11, 0.20, 0.41)], 0.070, (1, 0, 0.80), 0.40),
    (0, [(0.04, 0.60, 0.08), (0.11, 0.30, 0.33), (0.15, -0.06, 0.46)], 0.085, (1, 0, 0.90), 0.40),
    (0, [(0.04, 0.44, 0.09), (0.12, 0.12, 0.31), (0.17, -0.24, 0.40)], 0.080, (1, 0, 0.90), 0.40),
    (0, [(0.05, 0.66, 0.05), (0.17, 0.47, 0.18), (0.26, 0.24, 0.23)], 0.062, (1, 0, 0.40), 0.40),
    (0, [(0.06, 0.74, 0.00), (0.13, 0.54, -0.04), (0.16, 0.36, -0.09)], 0.045, (1, 0, -0.50), 0.40),
    # aletas de abajo (la franja turquesa): asoman entre la cola y el ala
    (2, [(0.06, 0.15, -0.02), (0.17, -0.28, -0.06), (0.23, -0.76, -0.20)], 0.095, (1, 0, -0.35), 0.30),
    (2, [(0.05, 0.00, -0.04), (0.10, -0.30, -0.12), (0.13, -0.58, -0.27)], 0.065, (1, 0, -0.50), 0.30),
    # ojo y branquias
    (3, [(0.048, 0.82, 0.045), (0.078, 0.74, 0.060), (0.088, 0.65, 0.045)], 0.022, (1, 0, -0.45), 0.20),
    (3, [(0.100, 0.44, 0.010), (0.118, 0.40, -0.010), (0.122, 0.36, -0.040)], 0.012, (0, 1, 0), 0.20),
    (3, [(0.104, 0.37, 0.010), (0.122, 0.33, -0.010), (0.126, 0.29, -0.040)], 0.012, (0, 1, 0), 0.20),
    (3, [(0.106, 0.30, 0.010), (0.124, 0.26, -0.010), (0.128, 0.22, -0.040)], 0.012, (0, 1, 0), 0.20),
]
HOJA_U, HOJA_V = 10, 2
HOJA_GROSOR = 0.22                  # panza de abajo de la hoja, en fraccion del medio ancho

ALA = [(0.14, 0.24, 0.12), (0.40, -0.28, 0.22), (0.54, -1.00, 0.38)]
ALA_ANCHO = 0.115
ALA_LADO = (1, 0, 0.30)
ALA_GROSOR = 0.014
ALA_HUECOS = 6                      # ovalos calados
ALA_HUECO_U = (0.30, 0.90)          # tramo del ala que ocupan
ALA_HUECO_LARGO = 0.40              # medio largo de cada ovalo, en fraccion del paso entre ovalos
ALA_HUECO_ALTO = 0.46               # medio alto, en fraccion del medio ancho del ala
ALA_HUECO_CENTRO = -0.05            # donde cae el centro del ovalo a traves del ala (-1..1)

# patas: (curva con la garra incluida, radio donde nace, segmentos)
PATAS = [
    ([(0.07, 0.62, -0.03), (0.30, 0.82, 0.00), (0.54, 0.56, -0.24), (0.44, 0.24, -0.46), (0.33, 0.20, -0.36)], 0.046, 9),
    ([(0.07, 0.50, -0.04), (0.21, 0.63, -0.04), (0.35, 0.42, -0.22), (0.27, 0.26, -0.36), (0.20, 0.25, -0.28)], 0.034, 7),
]
PATA_GARRA = 0.84                   # fraccion de la curva donde acaban los segmentos y empieza la garra
PATA_ESCALON = 0.36                 # cuanto ensancha cada segmento hacia su borde


# ----------------------------------------------------------------- primitivas
def bez(pts, t):
    p = [Vector(q) for q in pts]
    while len(p) > 1:
        p = [p[i].lerp(p[i + 1], t) for i in range(len(p) - 1)]
    return p[0]


def tang(pts, t):
    return (bez(pts, min(1.0, t + 1e-3)) - bez(pts, max(0.0, t - 1e-3))).normalized()


def espejo(pts, sx):
    return [(sx * x, y, z) for x, y, z in pts]


_cuenta = [0]


def _tono():
    _cuenta[0] += 1
    return (_cuenta[0] * 0.618034) % 1.0


def _marca(C, v, u, w, borde, tono):
    v[C["fu"]], v[C["fv"]], v[C["borde"]], v[C["tono"]] = u, w, borde, tono


def _cara(bm, vs, mat):
    vs = [v for i, v in enumerate(vs) if v not in vs[:i]]
    if len(vs) >= 3:
        try:
            bm.faces.new(vs).material_index = mat
        except ValueError:
            pass                            # cara repetida en una punta degenerada


def hoja(bm, C, mat, pts, ancho, lado, quilla, sx=1, U=HOJA_U, V=HOJA_V, perfil=None):
    """Lamina en lenteja: arriba una quilla, abajo una panza, los dos cantos compartidos."""
    pts = espejo(pts, sx)
    lado = Vector((sx * lado[0], lado[1], lado[2]))
    tono = _tono()
    arriba, abajo = [], []
    for a in range(U + 1):
        u = a / U
        c, T = bez(pts, u), tang(pts, u)
        L = (lado - T * lado.dot(T)).normalized()
        N = T.cross(L)
        if N.z < 0:
            N = -N
        w = perfil(u) if perfil else min(1.0, u / 0.18) ** 0.6 * (1.0 - u) ** 0.75
        w = max(0.03, w) * ancho if a < U else 0.0015
        fa, fb = [], []
        for b in range(V + 1):
            v = -1.0 + 2.0 * b / V
            p = c + L * (v * w)
            if b in (0, V):
                vt = bm.verts.new(p)
                _marca(C, vt, u, v, 1.0, tono)
                fa.append(vt)
                fb.append(vt)
            else:
                for fila, d in ((fa, quilla), (fb, -HOJA_GROSOR)):
                    vt = bm.verts.new(p + N * (d * w * (1.0 - abs(v))))
                    _marca(C, vt, u, v, abs(v), tono)
                    fila.append(vt)
        arriba.append(fa)
        abajo.append(fb)
    for a in range(U):
        for b in range(V):
            _cara(bm, [arriba[a][b], arriba[a + 1][b], arriba[a + 1][b + 1], arriba[a][b + 1]], mat)
            _cara(bm, [abajo[a][b + 1], abajo[a + 1][b + 1], abajo[a + 1][b], abajo[a][b]], mat)
    for a in (0, U):
        _cara(bm, arriba[a] + abajo[a][-2:0:-1], mat)


def tubo(bm, C, mat, pts, rx, rz, us, sx=1, lados=8, filo=1.0, sierra=None):
    """Seccion eliptica barrida por la curva. filo > 1 la vuelve rombo; sierra(u) marca los escalones."""
    pts = espejo(pts, sx)
    tono = _tono()

    def sp(x):
        return abs(x) ** filo * (1 if x >= 0 else -1)

    S = Vector((1, 0, 0))
    anillos = []
    for u in us:
        c, T = bez(pts, u), tang(pts, u)
        S = (S - T * S.dot(T)).normalized()         # transporte paralelo: la seccion no se retuerce
        W = T.cross(S)
        fila = []
        for i in range(lados):
            a = 2 * pi * i / lados
            vt = bm.verts.new(c + S * (rx(u) * sp(cos(a))) + W * (rz(u) * sp(sin(a))))
            _marca(C, vt, u, cos(a), sierra(u) if sierra else 0.0, tono)
            fila.append(vt)
        anillos.append(fila)
    for j in range(len(anillos) - 1):
        for i in range(lados):
            i2 = (i + 1) % lados
            _cara(bm, [anillos[j][i], anillos[j][i2], anillos[j + 1][i2], anillos[j + 1][i]], mat)
    _cara(bm, anillos[0][::-1], mat)
    _cara(bm, anillos[-1], mat)


def ala(bm, C, sx):
    pts = espejo(ALA, sx)
    lado = Vector((sx * ALA_LADO[0], ALA_LADO[1], ALA_LADO[2]))
    tono = _tono()
    u0, u1 = ALA_HUECO_U
    paso = (u1 - u0) / ALA_HUECOS
    huecos = [(u0 + paso * (k + 0.5), paso * ALA_HUECO_LARGO) for k in range(ALA_HUECOS)]
    us = {round(i / 28, 5) for i in range(29)}
    for uc, hu in huecos:
        us |= {round(uc + hu * cos(pi * k / 10), 5) for k in range(11)}
    filas = []
    for u in sorted(us):
        c, T = bez(pts, u), tang(pts, u)
        L = (lado - T * lado.dot(T)).normalized()
        w = max(0.0015, ALA_ANCHO * min(1.0, u / 0.22) ** 0.7 * (1.0 - u) ** 0.85)
        h = 0.0
        for uc, hu in huecos:
            if abs(u - uc) < hu:
                # los ovalos se achican hacia la punta, con el ala
                h = ALA_HUECO_ALTO * sqrt(max(0.0, 1.0 - ((u - uc) / hu) ** 2))
        a, b = ALA_HUECO_CENTRO - h, ALA_HUECO_CENTRO + h
        fila = []
        for v in (-1.0, (a - 1.0) / 2, a, b, (b + 1.0) / 2, 1.0):
            vt = bm.verts.new(c + L * (v * w))
            _marca(C, vt, u, v, max(abs(v), 1.0 if (h > 0 and v in (a, b)) else 0.0), tono)
            fila.append(vt)
        filas.append(fila)
    caras = []
    for j in range(len(filas) - 1):
        for i in (0, 1, 3, 4):                  # la tira del medio (2-3) es el hueco, o tiene ancho cero
            f = bm.faces.new((filas[j][i], filas[j + 1][i], filas[j + 1][i + 1], filas[j][i + 1]))
            f.material_index = 1
            caras.append(f)
    bmesh.ops.solidify(bm, geom=caras, thickness=ALA_GROSOR)


def construir():
    bm = bmesh.new()
    # atributos para la pintura (se borran antes de exportar): fu = a lo largo de la pieza, fv = a
    # traves (-1..1), borde = canto de la hoja o escalon del segmento, tono = un azar por pieza
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv", "borde", "tono")}

    def lin(n):
        return [i / n for i in range(n + 1)]

    rx, rz = CUERPO_RADIO
    tubo(bm, C, 0, CUERPO, lambda u: rx * (0.62 + 0.38 * sin(pi * min(1.0, u * 1.25)) ** 0.8) * (1.0 - 0.45 * u),
         lambda u: rz * (0.70 + 0.30 * sin(pi * u)) * (1.0 - 0.40 * u), lin(10), filo=1.25)
    rx, rz = CABEZA_RADIO
    tubo(bm, C, 0, CABEZA, lambda u: rx * (1.0 - u) ** 0.80 + 0.002, lambda u: rz * (1.0 - u) ** 0.62 + 0.002,
         lin(14), filo=1.30)
    rx, rz = COLA_RADIO

    def diente(u):
        return (u * COLA_PUAS) % 1.0 if u < 1.0 else 0.0

    us = sorted({(k + f) / COLA_PUAS for k in range(COLA_PUAS) for f in (0.0, 0.70, 0.97)} | {1.0})
    tubo(bm, C, 4, COLA, lambda u: rx * (1.0 - u) ** 0.75 * (0.55 + COLA_PUA * diente(u)) + 0.002,
         lambda u: rz * (1.0 - u) ** 0.75 * (0.75 + 0.35 * diente(u)) + 0.002, us, lados=6, sierra=diente)

    cuantas, y0, paso, largo, ancho, crece = LOMO
    for i in range(cuantas):
        y = y0 - paso * i
        z = 0.055 + 0.012 * i
        hoja(bm, C, 0, [(0, y, z), (0, y - largo * 0.5, z + LOMO_ALZA * 0.4), (0, y - largo, z + LOMO_ALZA)],
             ancho + crece * i, (1, 0, 0), 0.45, perfil=lambda u: sin(pi * u ** 0.75) ** 0.8)

    for sx in (1, -1):
        for mat, pts, ancho, lado, quilla in HOJAS:
            hoja(bm, C, mat, pts, ancho, lado, quilla, sx=sx)
        ala(bm, C, sx)
        for pts, r0, seg in PATAS:
            def escalon(u, seg=seg):
                return (u / PATA_GARRA * seg) % 1.0 if u < PATA_GARRA else 0.0

            def radio(u, r0=r0, seg=seg):
                if u < PATA_GARRA:
                    return r0 * (1.0 - 0.50 * u) * (0.78 + PATA_ESCALON * escalon(u))
                return r0 * (1.0 - 0.50 * PATA_GARRA) * 0.85 * ((1.0 - u) / (1.0 - PATA_GARRA)) ** 0.8 + 0.0015
            us = sorted({PATA_GARRA * (k + f) / seg for k in range(seg) for f in (0.0, 0.65, 0.97)}
                        | {PATA_GARRA + (1.0 - PATA_GARRA) * k / 5 for k in range(6)})
            tubo(bm, C, 4, pts, radio, radio, us, sx=sx, lados=6, sierra=escalon)

    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("Falce")
    bm.to_mesh(me)
    bm.free()
    for nombre, color, metal, rugoso in (("Placa", (0.03, 0.05, 0.12), 0.6, 0.40),
                                         ("Ala", (0.50, 0.55, 0.64), 0.7, 0.35),
                                         ("Aleta", (0.02, 0.38, 0.44), 0.4, 0.35),
                                         ("Luz", (0.10, 0.90, 1.00), 0.0, 0.30),
                                         ("Garra", (0.03, 0.04, 0.09), 0.6, 0.40)):
        m = bpy.data.materials.new(nombre)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rugoso
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=radians(38.0))
    ob = bpy.data.objects.new("Falce", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------- texturas
# Los colores se calibran en el BESTIARIO, no en el render de Blender: el sol del juego es fuerte y
# CALIDO: le suma rojo a todo, asi que un azul poco saturado (0,10 0,13 0,24) sale gris rosado. El azul
# marino del juego lleva el rojo casi a cero y el azul alto (medido: 0,097 0,136 0,216 de media en la
# textura daban 0,215 0,179 0,201 en pantalla).
TEX_LADO = 1024
TEX_MUESTRAS = 8            # sin bisel ni oclusion: el horneado es casi directo
TEX_MARGEN = 3
TEX_ISLA = 0.004
RELIEVE = 0.004             # profundidad del relieve del mapa de normales

MARINO = (0.003, 0.008, 0.040)          # la placa en sombra
AZUL = (0.006, 0.028, 0.150)             # la placa a la luz
ACERO = (0.025, 0.095, 0.380)              # la veta clara del cepillado
FILO = (0.08, 0.20, 0.58)               # el canto de cada placa
PLATA = (0.045, 0.110, 0.330)              # el ala
PLATA_SOMBRA = (0.010, 0.030, 0.110)
TURQUESA = (0.00, 0.50, 0.56)           # la aleta hacia su borde de salida
LUZ = (0.10, 0.90, 1.00)                # lo que emite: ojos, branquias y el canto de las aletas
GRANO = 55.0                # vetas del cepillado a traves de cada pieza (con 14 se leia como madera)
GRANO_LARGO = 0.7           # cuanto se estiran a lo largo (menos = mas largas)
ALETA_LUZ = 0.45            # cuanto emite la franja turquesa de la aleta (area ancha: se lee a tamano de juego)
ALETA_FILO_LUZ = 0.9        # cuanto emite su canto
# metal bajo a proposito: un espejo plano refleja el fondo y la pieza parece transparente
# y rugoso alto: en el juego el sol es calido y un brillo ancho tine de rosa el azul marino
PLACA_METAL, PLACA_RUGOSO = 0.20, 0.60
ALA_METAL, ALA_RUGOSO = 0.10, 0.75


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

    def vec(x, y, z):
        n = N.new("ShaderNodeCombineXYZ")
        for entrada, v in zip(n.inputs, (x, y, z)):
            pon(entrada, v)
        return n.outputs[0]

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

    u, v, borde, tono = atributo("fu"), atributo("fv"), atributo("borde"), atributo("tono")
    negro = (0.0, 0.0, 0.0)
    emite = negro
    # el cepillado: ruido muy estirado a lo largo de la pieza, distinto en cada una
    grano = ruido(vec(mate("MULTIPLY_ADD", v, GRANO, mate("MULTIPLY", tono, 37.0)),
                      mate("MULTIPLY", u, GRANO_LARGO), mate("MULTIPLY", tono, 11.0)), 1.0, 4.0)
    veta = mate("POWER", rampa(grano, 0.40, 0.80), 1.3)
    lado = mate("MULTIPLY_ADD", v, 0.5, 0.5)            # 0 el canto de dentro, 1 el de fuera
    canto = mate("POWER", borde, 7.0)

    if mat.name == "Placa":
        # la luz de la placa: una banda hacia su canto de fuera, y mas oscura donde nace (la tapa la anterior)
        banda = mate("MULTIPLY", mate("MULTIPLY_ADD", lado, 0.80, 0.20), rampa(u, 0.0, 0.45))
        base = mezcla(banda, MARINO, AZUL)
        base = mezcla(mate("MULTIPLY", veta, banda), base, ACERO)
        base = mezcla(mate("MULTIPLY", canto, 0.60), base, FILO)
        metal, rug = PLACA_METAL, mate("MULTIPLY_ADD", veta, -0.14, PLACA_RUGOSO)
        altura = mate("ADD", mate("MULTIPLY", grano, 0.2), mate("MULTIPLY", canto, 0.5))
    elif mat.name == "Ala":
        base = mezcla(mate("MULTIPLY_ADD", veta, 0.75, 0.25), PLATA_SOMBRA, PLATA)
        base = mezcla(mate("MULTIPLY", canto, 0.6), base, (0.12, 0.26, 0.62))
        metal, rug = ALA_METAL, mate("MULTIPLY_ADD", veta, -0.12, ALA_RUGOSO)
        altura = mate("MULTIPLY", grano, 0.2)
    elif mat.name == "Aleta":
        franja = mate("MULTIPLY", rampa(lado, 0.25, 0.95), rampa(u, 0.05, 0.45))
        base = mezcla(mate("MULTIPLY", franja, mate("MULTIPLY_ADD", veta, 0.5, 0.5)), MARINO, TURQUESA)
        emite = mezcla(mate("MULTIPLY", franja, ALETA_LUZ), negro, TURQUESA)
        filo_fuera = mate("MULTIPLY", canto, rampa(lado, 0.5, 0.9))
        emite = mezcla(mate("MULTIPLY", filo_fuera, ALETA_FILO_LUZ), emite, LUZ)
        base = mezcla(mate("MULTIPLY", filo_fuera, 0.8), base, MARINO)      # donde emite, el color base se apaga
        metal, rug = 0.35, 0.32
        altura = mate("MULTIPLY", grano, 0.2)
    elif mat.name == "Luz":
        base = (0.0, 0.05, 0.07)
        emite = mezcla(mate("SUBTRACT", 1.0, mate("MULTIPLY", canto, 0.5)), negro, LUZ)
        metal, rug, altura = 0.0, 0.25, 0.0
    else:   # Garra: patas y cola. "borde" trae el diente de sierra de cada segmento
        claro = mate("MULTIPLY", mate("POWER", borde, 2.0), mate("MULTIPLY_ADD", veta, 0.6, 0.4))
        base = mezcla(mate("POWER", borde, 1.5), MARINO, AZUL)
        base = mezcla(mate("MULTIPLY", claro, 0.55), base, ACERO)
        base = mezcla(mate("MULTIPLY", mate("POWER", borde, 9.0), 0.6), base, FILO)
        metal, rug = PLACA_METAL, 0.55
        altura = mate("ADD", mate("MULTIPLY", grano, 0.3), borde)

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
            ("base_color", "EMIT", "sRGB", (0.02, 0.03, 0.06, 1.0)),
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

    final = bpy.data.materials.new("Falce")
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
    p34 = Vector((1.5, -2.3, 2.2))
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
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "falce-09-juego.glb"),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=92)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
