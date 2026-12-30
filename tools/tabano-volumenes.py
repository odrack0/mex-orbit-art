"""Tabano-07: modelo de VOLUMENES (blockout) por piezas, construido por codigo.

Uso:
    blender --background --factory-startup --python tools/tabano-volumenes.py -- <carpeta_salida>

Produce en <carpeta_salida>:
    tabano-07-volumenes.blend   escena con las piezas separadas
    tabano-07-volumenes.glb     exportacion (solo las piezas)
    renders/*.png               tres-cuartos, superior, lateral, frontal, posterior + ortos.png
    reporte.txt                 medidas y conteo de triangulos

Fuente: las tres laminas de source/3d-models/procedural/tabano-07/concepto/.
Las medidas salen de la vista SUPERIOR de la lamina de geometria: 100 px = 1 unidad,
`s` = pixeles desde la punta del morro hacia la cola. Las otras vistas se reescalan a esa
(la lateral esta dibujada a 1,075x y la frontal a 1,42x).

Ejes (contrato de normalize-model.py): morro hacia +Y, alto en Z, simetria en X.
Z = 0 es el eje de los motores grandes.

Los brazos siguen el CONCEPTO (del casco a cada motor), no la vista superior de la lamina
de geometria (que une el motor chico con el grande).
"""
import bpy
import bmesh
import math
import os
import sys
from math import cos, pi, radians, sin
from mathutils import Matrix, Vector

# ----------------------------------------------------------------- diales
S_CENTRO = 320.0        # el `s` que cae en Y = 0

# casco: (s, medio ancho, techo z, panza z)
CASCO = [
    (0,   0.26, -0.28, -0.60),
    (30,  0.40, -0.08, -0.72),
    (80,  0.55,  0.22, -0.66),
    (150, 0.70,  0.44, -0.58),
    (230, 0.80,  0.54, -0.50),
    (320, 0.80,  0.52, -0.42),
    (400, 0.68,  0.44, -0.28),
    (500, 0.42,  0.38, -0.06),
    (560, 0.22,  0.36,  0.08),
    (600, 0.12,  0.34,  0.16),
]
# El casco es mas BAJO que la lamina lateral (1,04 de alto contra 1,28): manda el concepto
# en tres cuartos, a pedido del usuario (29-dic-2026).
CASCO_EXP = 3.0         # superelipse de la seccion: 2 = elipse, mas = mas cuadrada
CASCO_ESTACIONES = 44
CASCO_LADOS = 12        # la seccion es un POLIGONO de 12 lados (techo y costados planos)

# cabeza facetada: estaciones de 4 puntos por lado (s, x, z), del techo al menton.
# Tramos: hombro y mejilla de titanio; techo, quijada y panza de grafito.
CABEZA = [
    [(6, 0.16, -0.24), (0, 0.33, -0.33), (-6, 0.36, -0.52), (-2, 0.20, -0.68)],
    [(30, 0.22, -0.02), (30, 0.47, -0.14), (30, 0.50, -0.50), (30, 0.28, -0.80)],
    [(75, 0.26, 0.26), (75, 0.60, 0.10), (75, 0.63, -0.40), (75, 0.34, -0.76)],
    [(114, 0.26, 0.42), (114, 0.70, 0.22), (114, 0.72, -0.36), (114, 0.38, -0.70)],
]

# motores: (nombre, x, s del centro, z, radio, largo)
MOTOR_GRANDE = dict(x=1.48, s=432, z=0.0, r=0.60, largo=2.00)
MOTOR_CHICO = dict(x=0.90, s=132, z=-0.95, r=0.35, largo=1.28)
MOTOR_LADOS = 24 if os.environ.get("JUEGO") == "1" else 32    # la norma pide <= 24 en el juego

# placas rojas del lomo: hoja fina con un escalon encima
PLACA_S = (100, 530)
PLACA_T_INTERIOR = 20.0     # grados desde el techo: donde empieza (deja ver grafito junto a la columna)
PLACA_T_ANCHO = 40.0        # cuanto baja por el costado en su punto mas ancho
PLACA_GROSOR = 0.045
PLACA_ESCALON = 0.035       # la segunda capa, mas corta y estrecha
PLACA_CORTES = (100, 238, 394, 530)     # donde se parte la hoja (lineas de panel)
PLACA_HUECO = 4.0                       # ancho del corte, en px de lamina

# paneles del casco: (s0, s1, t0, t1). Dejan libres s 310-335 y 400-420 (brazos del motor grande)
PANELES_CASCO = [
    (128, 208, 77, 103), (335, 400, 77, 103), (425, 490, 77, 103),
    (150, 300, 108, 132), (312, 420, 108, 132),
]

# columna
COLUMNA_S = (120, 588)
COLUMNA_PASO = 34
COLUMNA_HUECO = 5
COLUMNA_MEDIO_ANCHO = 0.13
COLUMNA_ALTO = 0.10

# aletas de cola (los cuernos): raiz y punta
ALETA_RAIZ_S = (505, 596)
ALETA_PUNTA_S = (622, 668)
ALETA_PUNTA_X = 0.80
ALETA_PUNTA_Z = 0.98
ALETA_GROSOR = 0.07

# ----------------------------------------------------------------- materiales
def material(nombre, color, metal, rugoso, emision=0.0):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rugoso
    if emision > 0.0:
        b.inputs["Emission Color"].default_value = (*color, 1.0)
        b.inputs["Emission Strength"].default_value = emision
    return m


MATS = {}


def crear_materiales():
    MATS["grafito"] = material("Grafito", (0.045, 0.045, 0.05), 0.6, 0.55)
    MATS["titanio"] = material("Titanio", (0.42, 0.41, 0.40), 0.9, 0.42)
    MATS["pintura"] = material("Pintura", (0.30, 0.02, 0.035), 0.3, 0.45)
    MATS["emision"] = material("Emision", (1.0, 0.22, 0.04), 0.0, 0.5, emision=6.0)
    MATS["interior"] = material("Interior", (0.01, 0.01, 0.012), 0.2, 0.8)
    MATS["panel"] = material("Panel", (0.10, 0.10, 0.11), 0.7, 0.45)


# ----------------------------------------------------------------- utiles de malla
JUEGO = os.environ.get("JUEGO") == "1"     # JUEGO=1: exporta el asset del cliente (ver exportar_juego)
JUEGO_DIRECCIONES = 96      # direcciones de la prueba de "cara que no se ve desde ningun lado"
BISEL = 0.012           # ancho del bisel de las piezas duras (modificador, se aplica al exportar)
BISEL_ANGULO = 40.0     # solo se biselan las aristas mas cerradas que esto


def objeto(nombre, verts, caras, mats, mat_caras=None, origen=(0, 0, 0), bisel=0.0, suave=False):
    """mats: lista de nombres; mat_caras: indice de material por cara (o None = 0).
    bisel: ancho del modificador Bevel (0 = sin bisel). suave: sombreado liso salvo en los filos."""
    me = bpy.data.meshes.new(nombre)
    me.from_pydata([tuple(v) for v in verts], [], caras)
    for n in mats:
        me.materials.append(MATS[n])
    if mat_caras:
        for p, i in zip(me.polygons, mat_caras):
            p.material_index = i
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    if suave:
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=radians(35.0))
    ob = bpy.data.objects.new(nombre, me)
    ob.location = origen
    bpy.context.scene.collection.objects.link(ob)
    if bisel > 0.0 and not JUEGO:
        mod = ob.modifiers.new("Bisel", "BEVEL")
        mod.width = bisel
        mod.segments = 1
        mod.limit_method = "ANGLE"
        mod.angle_limit = radians(BISEL_ANGULO)
    return ob


def parche_cilindro(r0, r1, a0, a1, y0, y1, na=8, ny=2):
    """Solido sobre un cilindro de eje Y: de radio r0 a r1, angulos en grados (0 = arriba)."""
    g_f, g_d = [], []
    for i in range(ny):
        y = y0 + (y1 - y0) * i / (ny - 1)
        ff, fd = [], []
        for j in range(na):
            a = radians(a0 + (a1 - a0) * j / (na - 1))
            ff.append((r1 * sin(a), y, r1 * cos(a)))
            fd.append((r0 * sin(a), y, r0 * cos(a)))
        g_f.append(ff)
        g_d.append(fd)
    return solido_de_grillas(g_f, g_d)


def unir(solidos):
    """Varios (verts, caras) -> uno solo."""
    verts, caras = [], []
    for v, c in solidos:
        base = len(verts)
        verts += list(v)
        caras += [tuple(base + q for q in f) for f in c]
    return verts, caras


def solido_de_grillas(fuera, dentro):
    """Dos grillas ns x nt (listas de filas de puntos) -> solido cerrado."""
    ns, nt = len(fuera), len(fuera[0])
    verts = [p for fila in fuera for p in fila] + [p for fila in dentro for p in fila]
    o = lambda i, j: i * nt + j
    d = lambda i, j: ns * nt + i * nt + j
    caras = []
    for i in range(ns - 1):
        for j in range(nt - 1):
            caras.append((o(i, j), o(i + 1, j), o(i + 1, j + 1), o(i, j + 1)))
            caras.append((d(i, j), d(i, j + 1), d(i + 1, j + 1), d(i + 1, j)))
    for i in range(ns - 1):
        caras.append((o(i, 0), d(i, 0), d(i + 1, 0), o(i + 1, 0)))
        caras.append((o(i, nt - 1), o(i + 1, nt - 1), d(i + 1, nt - 1), d(i, nt - 1)))
    for j in range(nt - 1):
        caras.append((o(0, j), o(0, j + 1), d(0, j + 1), d(0, j)))
        caras.append((o(ns - 1, j), d(ns - 1, j), d(ns - 1, j + 1), o(ns - 1, j + 1)))
    return verts, caras


def marco(direccion, arriba=Vector((0, 0, 1))):
    d = direccion.normalized()
    lado = d.cross(arriba)
    if lado.length < 1e-4:
        lado = d.cross(Vector((1, 0, 0)))
    lado.normalize()
    return d, lado, lado.cross(d).normalized()


def barra(nombre, p0, p1, ancho, alto, mat="grafito"):
    p0, p1 = Vector(p0), Vector(p1)
    d, lado, arriba = marco(p1 - p0)
    verts = []
    for p in (p0, p1):
        for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            verts.append(p + lado * (sx * ancho / 2) + arriba * (sz * alto / 2))
    caras = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    return objeto(nombre, verts, caras, [mat], bisel=BISEL)


def cilindro(nombre, centro, eje, radio, largo, mat="titanio", lados=16):
    centro = Vector(centro)
    d, u, v = marco(Vector(eje))
    verts = []
    for signo in (-1, 1):
        for k in range(lados):
            a = 2 * pi * k / lados
            verts.append(centro + d * (signo * largo / 2) + (u * cos(a) + v * sin(a)) * radio)
    caras = [tuple(range(lados)), tuple(range(2 * lados - 1, lados - 1, -1))]
    for k in range(lados):
        k2 = (k + 1) % lados
        caras.append((k, k2, lados + k2, lados + k))
    return objeto(nombre, verts, caras, [mat], bisel=min(BISEL, radio * 0.2), suave=True)


def caja(nombre, centro, dims, mat, bisel=0.0):
    cx, cy, cz = centro
    dx, dy, dz = (d / 2 for d in dims)
    verts = [(cx + sx * dx, cy + sy * dy, cz + sz * dz)
             for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
    caras = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return objeto(nombre, verts, caras, [mat], bisel=bisel)


# ----------------------------------------------------------------- casco
def interp(col, s):
    """Hermite cubico (tangentes de Catmull-Rom) sobre la columna `col` de CASCO."""
    ks = [k[0] for k in CASCO]
    vs = [k[col] for k in CASCO]
    s = min(max(s, ks[0]), ks[-1])
    i = max(j for j in range(len(ks) - 1) if ks[j] <= s)

    def pend(j):
        a, b = max(j - 1, 0), min(j + 1, len(ks) - 1)
        return (vs[b] - vs[a]) / (ks[b] - ks[a])

    h = ks[i + 1] - ks[i]
    t = (s - ks[i]) / h
    t2, t3 = t * t, t * t * t
    return ((2 * t3 - 3 * t2 + 1) * vs[i] + (t3 - 2 * t2 + t) * h * pend(i)
            + (-2 * t3 + 3 * t2) * vs[i + 1] + (t3 - t2) * h * pend(i + 1))


def y_de(s):
    return (S_CENTRO - s) / 100.0


def casco_pt(s, t_grados, fuera=0.0, lado=1):
    """Punto de la piel del casco. t = 0 en el techo, 90 en el costado, 180 en la panza."""
    hw, techo, panza = interp(1, s), interp(2, s), interp(3, s)
    zc, hh = (techo + panza) / 2, (techo - panza) / 2
    e = 2.0 / CASCO_EXP

    def esquina(tg):
        t = radians(tg)
        return (hw * math.copysign(abs(sin(t)) ** e, sin(t)),
                hh * math.copysign(abs(cos(t)) ** e, cos(t)))

    # la piel es el poligono que une las esquinas (media faceta desfasadas: el techo es plano)
    paso = 360.0 / CASCO_LADOS
    k = math.floor((t_grados - paso / 2) / paso)
    ta = paso / 2 + paso * k
    f = (t_grados - ta) / paso
    (xa, za), (xb, zb) = esquina(ta), esquina(ta + paso)
    x, z = xa + (xb - xa) * f, za + (zb - za) * f
    n = Vector((-(zb - za), 0, xb - xa))        # normal de la faceta, hacia fuera
    if n.length > 1e-6:
        n.normalize()
    return Vector((lado * (x + n.x * fuera), y_de(s), zc + z + n.z * fuera))


def construir_casco():
    verts, caras = [], []
    ns, nt = CASCO_ESTACIONES, CASCO_LADOS
    s0, s1 = CASCO[0][0], CASCO[-1][0]
    for i in range(ns):
        s = s0 + (s1 - s0) * i / (ns - 1)
        for j in range(nt):
            verts.append(casco_pt(s, 360.0 * (j + 0.5) / nt))
    for i in range(ns - 1):
        for j in range(nt):
            j2 = (j + 1) % nt
            caras.append((i * nt + j, i * nt + j2, (i + 1) * nt + j2, (i + 1) * nt + j))
    caras.append(tuple(range(nt)))
    caras.append(tuple(range((ns - 1) * nt, ns * nt)))
    return objeto("Casco", verts, caras, ["grafito"])


def parche(nombre, s0, s1, t0, t1, fuera, grosor, mat, lado=1, ns=14, nt=8, hundido=0.03,
           bisel=0.0):
    """Placa pegada a la piel del casco. t0 y t1 pueden ser funciones de s."""
    f0 = t0 if callable(t0) else (lambda s: t0)
    f1 = t1 if callable(t1) else (lambda s: t1)
    g_fuera, g_dentro = [], []
    for i in range(ns):
        s = s0 + (s1 - s0) * i / (ns - 1)
        fila_f, fila_d = [], []
        for j in range(nt):
            t = f0(s) + (f1(s) - f0(s)) * j / (nt - 1)
            fila_f.append(casco_pt(s, t, fuera + grosor, lado))
            fila_d.append(casco_pt(s, t, -hundido, lado))
        g_fuera.append(fila_f)
        g_dentro.append(fila_d)
    verts, caras = solido_de_grillas(g_fuera, g_dentro)
    return objeto(nombre, verts, caras, [mat], bisel=bisel)


def construir_placas_y_cabeza():
    pa, pb = PLACA_S
    ea, eb = pa + 45, pb - 70

    def borde(s):
        return PLACA_T_INTERIOR + 2.0 + PLACA_T_ANCHO * sin(pi * (s - pa) / (pb - pa)) ** 0.6

    def borde_escalon(s):
        return PLACA_T_INTERIOR + 4.0 + PLACA_T_ANCHO * 0.52 * sin(pi * (s - ea) / (eb - ea)) ** 0.6

    for lado, sufijo in ((1, "D"), (-1, "I")):
        # la hoja va partida en tramos: los cortes son las lineas de panel
        cortes = PLACA_CORTES
        for k in range(len(cortes) - 1):
            parche("Placa_Lomo_%s_%d" % (sufijo, k), cortes[k] + PLACA_HUECO / 2,
                   cortes[k + 1] - PLACA_HUECO / 2, PLACA_T_INTERIOR, borde,
                   0.0, PLACA_GROSOR, "pintura", lado, ns=12, nt=9, bisel=BISEL)
        # escalon: una segunda hoja, mas corta y estrecha, pegada al borde interior
        parche("Placa_Escalon_" + sufijo, ea, eb, PLACA_T_INTERIOR + 2.0, borde_escalon,
               PLACA_GROSOR, PLACA_ESCALON, "pintura", lado, ns=22, nt=6, hundido=-PLACA_GROSOR,
               bisel=BISEL)
        # ranura de luz sobre la placa, en su parte baja
        parche("Luz_Lomo_" + sufijo, 215, 245, 47, 55, PLACA_GROSOR, 0.012, "emision", lado,
               ns=3, nt=3, hundido=-PLACA_GROSOR)
        # rejilla lateral: marco de panel y cinco lamas de luz en el costado plano
        parche("Marco_Rejilla_" + sufijo, 214, 308, 77, 103, 0.0, 0.022, "panel", lado,
               ns=6, nt=3, bisel=0.008)
        for k in range(5):
            parche("Luz_Rejilla_%s_%d" % (sufijo, k), 222 + 16 * k, 232 + 16 * k, 81, 99,
                   0.022, 0.012, "emision", lado, ns=2, nt=3, hundido=-0.022)
        # paneles del casco: costado plano y faceta baja, con huecos donde entran los brazos
        for k, (sa, sb, ta, tb) in enumerate(PANELES_CASCO):
            parche("Panel_Casco_%s_%d" % (sufijo, k), sa, sb, ta, tb, 0.0, 0.018, "panel", lado,
                   ns=6, nt=3, bisel=0.008)
        # ranura de luz en la mejilla
        caja("Luz_Mejilla_" + sufijo, (lado * 0.435, y_de(14), -0.515), (0.04, 0.15, 0.035),
             "emision")

    # cabeza facetada: un solo solido de secciones octogonales
    verts, caras, mc = [], [], []
    for est in CABEZA:
        anillo = est + [(s, -x, z) for (s, x, z) in reversed(est)]
        verts += [(x, y_de(s), z) for (s, x, z) in anillo]
    #          hombro mejilla quijada panza quijada mejilla hombro techo
    mat_tramo = [0, 0, 1, 1, 1, 0, 0, 1]
    for i in range(len(CABEZA) - 1):
        for j in range(8):
            j2 = (j + 1) % 8
            caras.append((i * 8 + j, i * 8 + j2, (i + 1) * 8 + j2, (i + 1) * 8 + j))
            mc.append(mat_tramo[j])
    caras.append(tuple(range(8)))
    mc.append(1)
    caras.append(tuple(range((len(CABEZA) - 1) * 8, len(CABEZA) * 8)))
    mc.append(1)
    objeto("Cabeza", verts, caras, ["titanio", "grafito"], mc, bisel=0.02)
    # visor y ceja sobre la cara frontal (inclinada: la ceja vuela sobre el visor)
    caja("Luz_Visor", (0, y_de(-3) + 0.005, -0.43), (0.46, 0.06, 0.075), "emision")
    caja("Ceja", (0, y_de(4), -0.305), (0.64, 0.14, 0.06), "titanio", bisel=0.012)
    # paneles de la franja central: uno por tramo de la cabeza
    for i in range(len(CABEZA) - 1):
        (s0, x0, z0), (s1, x1, z1) = CABEZA[i][0], CABEZA[i + 1][0]
        verts = []
        for f in (0.12, 0.88):
            s, x, z = s0 + (s1 - s0) * f, (x0 + (x1 - x0) * f) * 0.72, z0 + (z1 - z0) * f
            for sx, dz in ((-1, -0.03), (1, -0.03), (1, 0.028), (-1, 0.028)):
                verts.append((sx * x, y_de(s), z + dz))
        caras = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
        objeto("Panel_Cabeza_%d" % i, verts, caras, ["panel"], bisel=0.008)
    # remate de cola
    caja("Remate_Cola", (0, y_de(603), 0.25), (0.22, 0.09, 0.20), "panel", bisel=0.012)


def construir_columna():
    s = COLUMNA_S[0]
    k = 0
    while s + COLUMNA_PASO <= COLUMNA_S[1] + 1:
        sa, sb = s, s + COLUMNA_PASO - COLUMNA_HUECO
        verts = []
        for se in (sa, sb):
            w = min(COLUMNA_MEDIO_ANCHO, interp(1, se) * 0.85)
            z = interp(2, se)
            for sx, dz in ((-1, -0.06), (1, -0.06), (1, COLUMNA_ALTO), (-1, COLUMNA_ALTO)):
                verts.append((sx * w, y_de(se), z + dz))
        caras = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
        objeto("Columna_%02d" % k, verts, caras, ["titanio"], bisel=0.015)
        s += COLUMNA_PASO
        k += 1


# ----------------------------------------------------------------- motores
# perfil del torno: (y / largo, r / radio, material del tramo que EMPIEZA aqui)
#   0 titanio, 1 interior, 2 grafito
PERFIL_MOTOR = [
    (0.15, 0.00, 1), (0.15, 0.78, 1),
    (0.50, 0.82, 0), (0.50, 0.96, 0), (0.44, 1.00, 0),
    (0.30, 1.00, 2), (0.29, 0.94, 2), (0.24, 0.94, 2),
    (0.23, 1.00, 0),
    (-0.02, 1.00, 2), (-0.03, 0.955, 2), (-0.06, 0.955, 2),        # segunda ranura
    (-0.07, 1.00, 0), (-0.20, 1.00, 0), (-0.36, 0.90, 0),
    (-0.50, 0.70, 2), (-0.50, 0.52, 1), (-0.28, 0.40, 1),
    # aro interior de la tobera (los circulos concentricos de la vista posterior)
    (-0.28, 0.30, 0), (-0.46, 0.27, 0), (-0.46, 0.19, 1), (-0.30, 0.16, 1), (-0.30, 0.00, 1),
]


def torno(perfil, radio, largo, lados):
    verts, caras, mc, anillos = [], [], [], []
    for (yn, rn, _) in perfil:
        if rn <= 1e-6:
            anillos.append([len(verts)])
            verts.append((0, yn * largo, 0))
        else:
            fila = []
            for k in range(lados):
                a = 2 * pi * k / lados
                fila.append(len(verts))
                verts.append((rn * radio * sin(a), yn * largo, rn * radio * cos(a)))
            anillos.append(fila)
    for i in range(len(perfil) - 1):
        A, B, m = anillos[i], anillos[i + 1], perfil[i][2]
        for k in range(lados):
            k2 = (k + 1) % lados
            if len(A) == 1 and len(B) == 1:
                continue
            if len(A) == 1:
                caras.append((A[0], B[k], B[k2]))
            elif len(B) == 1:
                caras.append((A[k], B[0], A[k2]))
            else:
                caras.append((A[k], B[k], B[k2], A[k2]))
            mc.append(m)
    return verts, caras, mc


def construir_motor(nombre, cfg, lado):
    r, largo = cfg["r"], cfg["largo"]
    centro = (lado * cfg["x"], y_de(cfg["s"]), cfg["z"])
    v, c, mc = torno(PERFIL_MOTOR, r, largo, MOTOR_LADOS)
    objeto(nombre, v, c, ["titanio", "interior", "grafito"], mc, origen=centro, suave=True)

    # paneles del barril delantero: ocho placas entre las dos ranuras
    placas = [parche_cilindro(0.99 * r, 1.03 * r, 45.0 * k + 4.0, 45.0 * k + 41.0,
                              0.01 * largo, 0.21 * largo, na=5) for k in range(8)]
    v, c = unir(placas)
    objeto(nombre.replace("Motor", "Paneles"), v, c, ["titanio"], origen=centro, bisel=0.008)
    # collarin de anclaje, donde llegan los brazos
    v, c = parche_cilindro(0.98 * r, 1.05 * r, 0.0, 360.0, -0.19 * largo, -0.09 * largo, na=33)
    objeto(nombre.replace("Motor", "Collarin"), v, c, ["grafito"], origen=centro, bisel=0.008)
    # rejilla trasera en el costado de fuera (solo se lee en el motor grande)
    if r > 0.5:
        solidos = [parche_cilindro(0.90 * r, 0.985 * r, lado * 62.0, lado * 118.0,
                                   -0.44 * largo, -0.27 * largo, na=5)]
        for k in range(3):
            y = (-0.415 + 0.045 * k) * largo
            solidos.append(parche_cilindro(0.90 * r, 1.0 * r, lado * 68.0, lado * 112.0,
                                           y, y + 0.02 * largo, na=5))
        v, c = unir(solidos)
        objeto(nombre.replace("Motor", "Rejilla"), v, c, ["panel"], origen=centro)

    # helice: buje + tres aspas, pieza aparte con el origen en el eje (puede girar en Y)
    verts, caras = [], []
    n = 12
    y0, y1 = 0.20 * largo, 0.47 * largo
    for y in (y0, y1):
        for k in range(n):
            a = 2 * pi * k / n
            verts.append((0.17 * r * sin(a), y, 0.17 * r * cos(a)))
    caras.append(tuple(range(n)))
    caras.append(tuple(range(2 * n - 1, n - 1, -1)))
    for k in range(n):
        k2 = (k + 1) % n
        caras.append((k, k2, n + k2, n + k))
    for i in range(3):
        a = 2 * pi * i / 3 + pi
        rad = Vector((sin(a), 0, cos(a)))
        tan = Vector((cos(a), 0, -sin(a)))
        base = len(verts)
        for rr in (0.12 * r, 0.80 * r):
            for sy, st in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = rad * rr + tan * (st * 0.055 * r) + Vector((0, 0.37 * largo + sy * 0.035 * largo, 0))
                verts.append(tuple(p))
        for f in [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]:
            caras.append(tuple(base + q for q in f))
    objeto(nombre.replace("Motor", "Helice"), verts, caras, ["grafito"], origen=centro,
           bisel=0.008)

    # capota roja: parche de cilindro arriba, volcado hacia fuera, con un escalon encima
    a_c = lado * 22.0
    v, c = unir([
        parche_cilindro(0.95 * r, 1.10 * r, a_c - 58.0, a_c + 58.0, -0.34 * largo, 0.16 * largo,
                        na=11),
        parche_cilindro(1.08 * r, 1.15 * r, a_c - 44.0, a_c + 44.0, -0.30 * largo, 0.02 * largo,
                        na=9),
    ])
    objeto(nombre.replace("Motor", "Capota"), v, c, ["pintura"], origen=centro, bisel=BISEL)


# ----------------------------------------------------------------- brazos y cola
def construir_brazos():
    G, C = MOTOR_GRANDE, MOTOR_CHICO
    for lado, suf in ((1, "D"), (-1, "I")):
        yg, yc = y_de(G["s"]), y_de(C["s"])
        xg = lado * (G["x"] - G["r"] * 0.92)
        # motor grande: dos barras desde el costado del casco
        a0 = casco_pt(318, 88, -0.05, lado)
        a1 = Vector((xg, yg + 0.55, 0.05))
        barra("Brazo_G_Del_" + suf, a0, a1, 0.13, 0.16)
        b0 = casco_pt(415, 88, -0.05, lado)
        b1 = Vector((xg, yg - 0.25, 0.05))
        barra("Brazo_G_Tras_" + suf, b0, b1, 0.13, 0.16)
        barra("Brazo_G_Diag_" + suf, a0.lerp(a1, 0.15), b1, 0.09, 0.10)
        jg = a0.lerp(a1, 0.5) + Vector((0, 0, 0.02))
        cilindro("Junta_G_" + suf, jg, (0, 0, 1), 0.13, 0.22)
        cilindro("Perno_G_" + suf, jg, (0, 0, 1), 0.055, 0.28, mat="grafito", lados=8)
        for nom, p in (("Del", a0), ("Tras", b0)):
            cilindro("Anclaje_G_%s_%s" % (nom, suf), p + Vector((lado * 0.07, 0, 0)), (1, 0, 0),
                     0.14, 0.10, mat="titanio", lados=12)
        # motor chico: cuelga bajo el costado, con la junta a la vista de perfil
        c0 = casco_pt(212, 108, -0.05, lado)
        c1 = Vector((lado * C["x"], yc - C["largo"] * 0.30, C["z"] + C["r"] * 0.85))
        barra("Brazo_C_Tras_" + suf, c0, c1, 0.12, 0.14)
        jc = c0.lerp(c1, 0.5)
        cilindro("Junta_C_" + suf, jc, (1, 0, 0), 0.12, 0.20)
        cilindro("Perno_C_" + suf, jc, (1, 0, 0), 0.05, 0.26, mat="grafito", lados=8)
        d0 = casco_pt(128, 125, -0.05, lado)
        d1 = Vector((lado * C["x"], yc + C["largo"] * 0.05, C["z"] + C["r"] * 0.85))
        barra("Brazo_C_Del_" + suf, d0, d1, 0.12, 0.14)
        # silleta sobre el motor chico, donde apoyan los dos brazos
        barra("Silleta_C_" + suf, c1 + Vector((0, -0.08, 0.02)), d1 + Vector((0, 0.08, 0.02)),
              0.20, 0.10, mat="panel")


def construir_aletas():
    for lado, suf in ((1, "D"), (-1, "I")):
        r0, r1 = ALETA_RAIZ_S
        p0, p1 = ALETA_PUNTA_S
        pts = [
            Vector((lado * 0.07, y_de(r0), interp(2, r0) - 0.05)),
            Vector((lado * 0.07, y_de(r1), interp(2, r1) - 0.10)),
            Vector((lado * ALETA_PUNTA_X, y_de(p1), ALETA_PUNTA_Z)),
            Vector((lado * ALETA_PUNTA_X, y_de(p0), ALETA_PUNTA_Z)),
        ]
        # mas gruesa en la raiz que en la punta
        n = (pts[1] - pts[0]).cross(pts[3] - pts[0]).normalized()
        g = [ALETA_GROSOR * 1.7, ALETA_GROSOR * 1.7, ALETA_GROSOR * 0.6, ALETA_GROSOR * 0.6]
        verts = [p + n * (e / 2) for p, e in zip(pts, g)] + [p - n * (e / 2) for p, e in zip(pts, g)]
        caras = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
        objeto("Aleta_" + suf, verts, caras, ["pintura"], bisel=BISEL)
        # pilon: el carenado de grafito de la raiz
        barra("Pilon_Aleta_" + suf, pts[0].lerp(pts[3], 0.04), pts[1].lerp(pts[2], 0.04),
              0.17, 0.15, mat="panel")


# ----------------------------------------------------------------- render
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


def preparar_escena():
    sc = bpy.context.scene
    # Cycles en CPU: no pide contexto de GPU, asi que corre igual sin ventana ni driver
    # (EEVEE en --background se cae en DRW_gpu_context_create si no hay GPU a mano).
    sc.render.engine = "CYCLES"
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
        ob = bpy.data.objects.new(nombre, luz)
        ob.rotation_euler = [radians(a) for a in rot]
        sc.collection.objects.link(ob)


def renderizar(carpeta):
    sc = bpy.context.scene
    os.makedirs(carpeta, exist_ok=True)
    c = Vector((0, -0.15, 0))
    pos34 = Vector((-6.4, 7.6, 6.6))
    vistas = [
        ("tres-cuartos", camara("Cam_34", pos34, c - pos34, (0, 0, 1), lente=50.0), (1400, 900)),
        ("superior", camara("Cam_Sup", c + Vector((0, 0, 12)), (0, 0, -1), (1, 0, 0), orto=7.6), (900, 520)),
        ("lateral", camara("Cam_Lat", c + Vector((-12, 0, 0)), (1, 0, 0), (0, 0, 1), orto=7.6), (900, 520)),
        ("frontal", camara("Cam_Fro", c + Vector((0, 12, 0)), (0, -1, 0), (0, 0, 1), orto=5.4), (900, 520)),
        ("posterior", camara("Cam_Pos", c + Vector((0, -12, 0)), (0, 1, 0), (0, 0, 1), orto=5.4), (900, 520)),
    ]
    rutas = {}
    for nombre, cam, (w, h) in vistas:
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = w, h
        sc.render.filepath = os.path.join(carpeta, nombre + ".png")
        bpy.ops.render.render(write_still=True)
        rutas[nombre] = sc.render.filepath
    # hoja con las cuatro ortogonales, en el orden de la lamina de geometria
    import numpy as np
    w, h = 900, 520
    hoja = np.zeros((2 * h, 2 * w, 4), dtype=np.float32)
    for k, nombre in enumerate(("superior", "lateral", "frontal", "posterior")):
        img = bpy.data.images.load(rutas[nombre])
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        fila, col = k // 2, k % 2
        hoja[(1 - fila) * h:(2 - fila) * h, col * w:(col + 1) * w] = px.reshape(h, w, 4)
    out = bpy.data.images.new("ortos", 2 * w, 2 * h, alpha=True)
    out.pixels.foreach_set(hoja.ravel())
    out.filepath_raw = os.path.join(carpeta, "ortos.png")
    out.file_format = "PNG"
    out.save()


# ----------------------------------------------------------------- principal
def main():
    salida = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "."
    salida = os.path.abspath(salida)
    os.makedirs(salida, exist_ok=True)
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)

    crear_materiales()
    construir_casco()
    construir_placas_y_cabeza()
    construir_columna()
    for lado, suf in ((1, "D"), (-1, "I")):
        construir_motor("Motor_Grande_" + suf, MOTOR_GRANDE, lado)
        construir_motor("Motor_Chico_" + suf, MOTOR_CHICO, lado)
    construir_brazos()
    construir_aletas()

    piezas = [o for o in bpy.data.objects if o.type == "MESH"]
    dg = bpy.context.evaluated_depsgraph_get()
    tris = 0
    for o in piezas:                # con los modificadores (biseles) aplicados
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        tris += sum(len(p.vertices) - 2 for p in me.polygons)
        ev.to_mesh_clear()
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for o in piezas:
        for v in o.data.vertices:
            p = o.matrix_world @ v.co
            lo = Vector(map(min, lo, p))
            hi = Vector(map(max, hi, p))
    dim = hi - lo
    reporte = ("piezas     %d\ntriangulos %d\nancho X    %.3f\nlargo Y    %.3f\nalto Z     %.3f\n"
               % (len(piezas), tris, dim.x, dim.y, dim.z))
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)

    if JUEGO:
        exportar_juego(salida)
        return
    for o in bpy.data.objects:
        o.select_set(o.type == "MESH")
    bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "tabano-07-volumenes.glb"),
                              use_selection=True, export_apply=True)
    preparar_escena()
    renderizar(os.path.join(salida, "renders"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(salida, "tabano-07-volumenes.blend"))


# ----------------------------------------------------------------- asset de juego
def _esfera(n):
    """n direcciones repartidas por la esfera (espiral de Fibonacci)."""
    dirs = []
    for i in range(n):
        z = 1.0 - 2.0 * (i + 0.5) / n
        r = math.sqrt(max(0.0, 1.0 - z * z))
        a = pi * (3.0 - math.sqrt(5.0)) * i
        dirs.append(Vector((r * cos(a), r * sin(a), z)))
    return dirs


def exportar_juego(salida):
    """JUEGO=1: el asset que entra al cliente.

    - sin biseles (a tamanio de juego miden menos de un pixel: la auditoria los cuenta ocultos);
    - UNA malla por material (el cliente solo trata la superficie 0 de cada MeshInstance3D:
      con varias superficies en una malla, la emision no pulsaria);
    - las helices quedan aparte, con el origen en su eje;
    - se borran las caras que no se ven desde NINGUNA direccion (lo enterrado bajo otra pieza);
    - marcadores tobera_1..4 y canon_izq/der para el cliente (ancho de boca en la escala).
    """
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    piezas = [o for o in bpy.data.objects if o.type == "MESH"]
    helices = [o for o in piezas if o.name.startswith("Helice")]

    # 1. todo el modelo en coordenadas de mundo, para el arbol de oclusion
    tv, tf = [], []
    for o in piezas:
        base = len(tv)
        tv += [o.matrix_world @ v.co for v in o.data.vertices]
        tf += [tuple(base + i for i in p.vertices) for p in o.data.polygons]
    arbol = BVHTree.FromPolygons(tv, tf)
    # el pivote va al centro de la caja: el giro del cliente es sobre el origen
    centro = Vector([(min(v[i] for v in tv) + max(v[i] for v in tv)) / 2 for i in range(3)])
    dirs = _esfera(JUEGO_DIRECCIONES)

    def se_ve(pts, n, propia):
        # Un choque con la PROPIA cara no cuenta: en un quad alabeado (la aleta, la cabeza) el
        # centro cae por debajo de la diagonal con que el arbol lo triangula, el rayo nace
        # dentro del solido y la cara entera salia "oculta" (medido: una aleta sin tapas).
        for p in pts:
            for d in dirs:
                if d.dot(n) <= 0.05:
                    continue
                q = p + n * 1e-3
                for _ in range(3):
                    loc, _n, idx, _dist = arbol.ray_cast(q, d)
                    if loc is None:
                        return True
                    if idx != propia:
                        break
                    q = loc + d * 1e-4
        return False

    # 2. caras visibles, agrupadas por material (las helices, por objeto)
    grupos, total, ocultas = {}, 0, 0
    for o in piezas:
        me, mw = o.data, o.matrix_world
        rot = mw.to_3x3()
        for p in me.polygons:
            co = [mw @ me.vertices[i].co for i in p.vertices]
            c = sum(co, Vector()) / len(co)
            total += 1
            orden = list(p.vertices)
            if not se_ve([c] + [c.lerp(q, 0.7) for q in co], (rot @ p.normal).normalized(),
                         total - 1):
                ocultas += 1
                continue
            clave = o.name if o in helices else "Tabano"
            vs, fs, su, mi = grupos.setdefault(clave, ([], [], [], []))
            if o in helices:
                co = [me.vertices[i].co.copy() for i in orden]          # locales: origen en el eje
            else:
                co = [q - centro for q in co]
            fs.append(tuple(range(len(vs), len(vs) + len(co))))
            vs.extend(co)
            su.append(p.use_smooth)
            mi.append(me.materials[p.material_index].name)

    origenes = {o.name: o.location - centro for o in helices}
    for o in piezas:
        bpy.data.objects.remove(o)

    # 3. una malla por grupo (el cuerpo entero y cada helice), soldada y sin degenerados.
    #    Cada cara conserva su material: el horneado lo necesita; al final queda UNO solo.
    tris, mallas = 0, []
    for clave, (vs, fs, su, mi) in grupos.items():
        me = bpy.data.meshes.new(clave)
        me.from_pydata([tuple(v) for v in vs], [], fs)
        nombres = sorted(set(mi))
        for n in nombres:
            me.materials.append(bpy.data.materials[n])
        for p, s, n in zip(me.polygons, su, mi):
            p.use_smooth = s
            p.material_index = nombres.index(n)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
        # caras repetidas (dos piezas que comparten pared): queda una sola
        bm.verts.index_update()      # tras soldar, los indices viejos ya no valen
        vistas, sobran = set(), []
        for f in bm.faces:
            firma = frozenset(v.index for v in f.verts)
            if firma in vistas:
                sobran.append(f)
            vistas.add(firma)
        bmesh.ops.delete(bm, geom=sobran, context="FACES")
        bm.to_mesh(me)
        bm.free()
        me.set_sharp_from_angle(angle=radians(35.0))
        tris += sum(len(p.vertices) - 2 for p in me.polygons)
        ob = bpy.data.objects.new(clave, me)
        ob.location = origenes.get(clave, (0, 0, 0))
        bpy.context.scene.collection.objects.link(ob)
        mallas.append(ob)

    informe_uv = texturizar(mallas, salida, centro)

    # 4. marcadores: la boca de cada tobera (su punto mas trasero) y las bocas de disparo
    def marcador(nombre, pos, ancho):
        e = bpy.data.objects.new(nombre, None)
        e.empty_display_type = "PLAIN_AXES"
        e.empty_display_size = 0.05
        e.location = Vector(pos) - centro
        e.scale = (ancho, ancho, ancho)
        bpy.context.scene.collection.objects.link(e)

    k = 1
    for cfg in (MOTOR_GRANDE, MOTOR_CHICO):
        for lado in (-1, 1):
            marcador("tobera_%d" % k, (lado * cfg["x"], y_de(cfg["s"]) - 0.5 * cfg["largo"], cfg["z"]),
                     2 * 0.52 * cfg["r"])
            k += 1
    for nombre, lado in (("canon_izq", -1), ("canon_der", 1)):
        marcador(nombre, (lado * 0.36, y_de(-6), -0.50), 0.05)

    reporte = ("caras      %d\nocultas    %d (%.1f %%)\ntriangulos %d\nmallas     %d\n"
               % (total, ocultas, 100.0 * ocultas / total, tris, len(grupos))) + informe_uv + "\n"
    print(reporte)
    with open(os.path.join(salida, "reporte-juego.txt"), "w") as f:
        f.write(reporte)
    for o in bpy.data.objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "tabano-07-juego.glb"),
                              use_selection=True, export_apply=True,
                              export_image_format="JPEG", export_image_quality=92)
    preparar_escena()
    renderizar(os.path.join(salida, "renders-juego"))


# ----------------------------------------------------------------- texturas y desgaste
TEX_LADO = 1024         # el contrato del cliente (validar-modelo.py): mapas de 1024
TEX_MUESTRAS = 24       # muestras de Cycles al hornear (el bisel y la oclusion son de rayos)
TEX_MARGEN = 2          # px de sangrado alrededor de cada isla
TEX_ISLA = float(os.environ.get("TEX_ISLA", 0.003))     # separacion entre islas de UV (fraccion del atlas)
UV_ANGULO = float(os.environ.get("UV_ANGULO", 66.0))    # smart_project: hasta que angulo dos caras van en la misma isla
UV_ESPEJO = os.environ.get("UV_ESPEJO", "1") == "1"      # la mitad izquierda reutiliza las UV de la derecha
# materiales cuyas islas se encogen en el atlas (casi no se ven o son un color liso)
UV_ENCOGER = {"Interior": float(os.environ.get("UV_INTERIOR", 0.35))}
BISEL_HORNEADO = 0.025  # radio del bisel que se hornea al mapa de normales (unidades del modelo)
FILO_ANCHO = 0.03       # hasta donde llega el desgaste desde una arista

# Por material: color, metal, rugosidad · lo que asoma en el filo (color, metal, rugosidad) ·
# cuanto se gasta el filo · desconchones (0..1) · mugre en los rincones (0..1)
DESGASTE = {
    "Pintura":  ((0.30, 0.02, 0.035), 0.30, 0.45, (0.55, 0.53, 0.50), 1.0, 0.32, 1.0, 1.0, 0.50),
    "Titanio":  ((0.35, 0.34, 0.33), 0.90, 0.42, (0.78, 0.77, 0.75), 1.0, 0.22, 0.7, 0.0, 0.60),
    "Grafito":  ((0.045, 0.045, 0.05), 0.60, 0.55, (0.24, 0.24, 0.25), 0.9, 0.35, 0.8, 0.0, 0.30),
    "Panel":    ((0.10, 0.10, 0.11), 0.70, 0.45, (0.36, 0.36, 0.37), 0.9, 0.30, 0.8, 0.0, 0.40),
    "Interior": ((0.01, 0.01, 0.012), 0.20, 0.80, (0.03, 0.03, 0.03), 0.2, 0.80, 0.2, 0.0, 0.0),
    "Emision":  ((0.0, 0.0, 0.0), 0.0, 0.50, (0.0, 0.0, 0.0), 0.0, 0.50, 0.0, 0.0, 0.0),
}
EMISION_COLORES = ((1.0, 0.16, 0.02), (1.0, 0.45, 0.12))    # del fondo de la lama a su nucleo


# Detalle de superficie de la lamina de texturas: titanio cepillado con juntas de panel y
# tornillos en los motores, y grano en la pintura. Va al color, a la rugosidad y al mapa de normales.
CEPILLADO = 40.0                # vetas por unidad a lo largo de la nave (0 = titanio liso)
CEPILLADO_FUERZA = 0.24         # cuanto mueven las vetas la rugosidad y el tono
PANELES_MOTOR = ((8, 8), (6, 6))    # (paneles por vuelta, anillos a lo largo): motor grande, motor chico
JUNTA = 0.022                   # ancho de la junta entre paneles (por debajo de ~0,012 no llega a un pixel)
TORNILLO = 0.026                # radio del tornillo (0 = sin tornillos)
GRANO = 42.0                    # escala del grano de la pintura (0 = pintura lisa)
GRANO_FUERZA = 0.35             # relieve del grano en el mapa de normales
RELIEVE = 0.012                 # profundidad de juntas y tornillos en el mapa de normales


# Calcas: NO vienen de las laminas de concepto (no traen ninguna); son diseno propio.
# Se proyectan por posicion dentro del material, asi el desgaste les pasa por encima.
CALCA_TEXTO = "07"              # numero de casco sobre la capota de los motores grandes ("" = sin numero)
CALCA_ALTO = 0.42               # alto del numero, en unidades del modelo
CALCA_COLOR = (0.80, 0.78, 0.74)
FRANJA = (0.31, 0.43)           # banda de aviso en la boca del motor, en fracciones de su largo (None = sin franja)
FRANJA_PARES = (12, 8)          # pares amarillo/negro alrededor del motor grande y del chico
FRANJA_COLORES = ((0.78, 0.50, 0.03), (0.02, 0.02, 0.02))


def _imagen_texto(texto, alto_px=256):
    """Rasteriza un texto con la fuente de Blender a una imagen de mascara. Devuelve (imagen, ancho/alto)."""
    import numpy as np
    cu = bpy.data.curves.new("calca", "FONT")
    cu.body = texto
    ob = bpy.data.objects.new("calca", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob)
    bpy.data.objects.remove(ob)
    me.calc_loop_triangles()
    P = np.array([v.co[:2] for v in me.vertices])
    T = np.array([t.vertices[:] for t in me.loop_triangles])
    if len(T) == 0:
        raise RuntimeError("el texto de la calca no dio malla: " + texto)
    lo, hi = P.min(0), P.max(0)
    borde = 0.06 * (hi[1] - lo[1])
    lo, hi = lo - borde, hi + borde
    f = 4                                               # supermuestreo
    H = alto_px * f
    W = int(round(H * (hi[0] - lo[0]) / (hi[1] - lo[1]) / f)) * f
    xs = lo[0] + (np.arange(W) + 0.5) * (hi[0] - lo[0]) / W
    ys = lo[1] + (np.arange(H) + 0.5) * (hi[1] - lo[1]) / H
    X, Y = np.meshgrid(xs, ys)
    m = np.zeros((H, W), bool)
    for a, b, c in P[T]:
        d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(d) < 1e-12:
            continue
        u = ((X - a[0]) * (c[1] - a[1]) - (Y - a[1]) * (c[0] - a[0])) / d
        v = ((b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0])) / d
        m |= (u >= 0) & (v >= 0) & (u + v <= 1)
    g = m.reshape(H // f, f, W // f, f).mean((1, 3)).astype(np.float32)
    img = bpy.data.images.new("calca_" + texto, W // f, H // f, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.repeat(g[:, :, None], 4, 2).ravel())
    bpy.data.meshes.remove(me)
    print("calca %r: %d x %d px, cobertura %.1f %%" % (texto, W // f, H // f, 100 * g.mean()))
    if not 0.05 < g.mean() < 0.9:
        raise RuntimeError("calca vacia o llena: cobertura %.3f" % g.mean())
    return img, float(W) / H


def _nodos_desgaste(mat, centro, calca):
    """Rehace el material como arbol procedural y devuelve sus salidas por pase de horneado."""
    color, metal, rug, c_filo, m_filo, r_filo, gan, desc, mugre = DESGASTE[mat.name]
    N, L = mat.node_tree.nodes, mat.node_tree.links
    N.clear()

    def rgba(c):
        return (c[0], c[1], c[2], 1.0)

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

    def mezcla_color(f, a, b):
        n = N.new("ShaderNodeMix")
        n.data_type = "RGBA"
        pon(n.inputs[0], f)
        pon(n.inputs[6], a)
        pon(n.inputs[7], b)
        return n.outputs[2]

    def mezcla(f, a, b):
        n = N.new("ShaderNodeMix")
        n.data_type = "FLOAT"
        pon(n.inputs[0], f)
        pon(n.inputs[2], a)
        pon(n.inputs[3], b)
        return n.outputs[0]

    coord = N.new("ShaderNodeTexCoord").outputs["Object"]

    def ruido(escala):
        n = N.new("ShaderNodeTexNoise")
        L.new(coord, n.inputs["Vector"])
        n.inputs["Scale"].default_value = escala
        n.inputs["Detail"].default_value = 4.0
        return n.outputs[0]

    fino, medio, grande = ruido(45.0), ruido(9.0), ruido(2.2)

    # CALCAS, por posicion en el modelo (las mallas no tienen transformacion: mundo = modelo)
    pintado = rgba(color)
    xyz = N.new("ShaderNodeSeparateXYZ")
    L.new(N.new("ShaderNodeNewGeometry").outputs["Position"], xyz.inputs[0])
    px, py, pz = xyz.outputs
    if mat.name == "Pintura" and calca:
        img, aspecto = calca
        cfg = MOTOR_GRANDE
        ancho = CALCA_ALTO * aspecto
        for lado in (-1, 1):
            cx = lado * (cfg["x"] + 0.19) - centro.x
            cy = y_de(cfg["s"]) - 0.14 * cfg["largo"] - centro.y
            uv = N.new("ShaderNodeCombineXYZ")
            pon(uv.inputs[0], mate("MULTIPLY_ADD", px, 1.0 / ancho, 0.5 - cx / ancho))
            pon(uv.inputs[1], mate("MULTIPLY_ADD", py, 1.0 / CALCA_ALTO, 0.5 - cy / CALCA_ALTO))
            tex = N.new("ShaderNodeTexImage")
            tex.image = img
            tex.extension = "CLIP"
            L.new(uv.outputs[0], tex.inputs["Vector"])
            arriba = mate("GREATER_THAN", pz, cfg["z"] + 0.5 * cfg["r"] - centro.z)
            pintado = mezcla_color(mate("MULTIPLY", tex.outputs["Color"], arriba), pintado,
                                   rgba(CALCA_COLOR))
    if mat.name == "Titanio" and FRANJA:
        for cfg, pares in zip((MOTOR_GRANDE, MOTOR_CHICO), FRANJA_PARES):
            ya = y_de(cfg["s"]) + FRANJA[0] * cfg["largo"] - centro.y
            yb = y_de(cfg["s"]) + FRANJA[1] * cfg["largo"] - centro.y
            for lado in (-1, 1):
                dx = mate("SUBTRACT", px, lado * cfg["x"] - centro.x)
                dz = mate("SUBTRACT", pz, cfg["z"] - centro.z)
                radio = mate("SQRT", mate("ADD", mate("MULTIPLY", dx, dx), mate("MULTIPLY", dz, dz)))
                # pares ENTEROS alrededor: la franja cierra sin costura en el angulo +-180
                fase = mate("ADD", mate("MULTIPLY", mate("ARCTAN2", dx, dz), pares / (2 * pi)),
                            mate("MULTIPLY", mate("SUBTRACT", py, ya), 1.0 / (yb - ya)))
                raya = mate("GREATER_THAN", mate("FRACT", fase), 0.5)
                dentro = mate("MULTIPLY",
                              mate("MULTIPLY", mate("GREATER_THAN", radio, 0.92 * cfg["r"]),
                                   mate("LESS_THAN", radio, 1.08 * cfg["r"])),
                              mate("MULTIPLY", mate("GREATER_THAN", py, ya), mate("LESS_THAN", py, yb)))
                pintado = mezcla_color(dentro, pintado,
                                       mezcla_color(raya, rgba(FRANJA_COLORES[0]), rgba(FRANJA_COLORES[1])))

    # DETALLE DE SUPERFICIE: sombra (oscurece el color), rug_mas (suma a la rugosidad), altura (relieve)
    sombra, rug_mas, altura = 0.0, 0.0, 0.0
    if mat.name == "Titanio":
        if CEPILLADO > 0.0:
            estirado = N.new("ShaderNodeCombineXYZ")
            pon(estirado.inputs[0], mate("MULTIPLY", px, 2.0))
            pon(estirado.inputs[1], mate("MULTIPLY", py, CEPILLADO))
            pon(estirado.inputs[2], mate("MULTIPLY", pz, 2.0))
            vetas = N.new("ShaderNodeTexNoise")
            L.new(estirado.outputs[0], vetas.inputs["Vector"])
            vetas.inputs["Scale"].default_value = 1.0
            vetas.inputs["Detail"].default_value = 3.0
            veta = mate("SUBTRACT", vetas.outputs[0], 0.5)
            rug_mas = mate("MULTIPLY", veta, 2.0 * CEPILLADO_FUERZA)
            sombra = mate("MULTIPLY", veta, CEPILLADO_FUERZA)
        # juntas y tornillos: en el espacio (arco, largo) de cada motor; |x| dobla los dos lados
        absx = mate("ABSOLUTE", mate("ADD", px, centro.x))
        for cfg, (por_vuelta, anillos) in zip((MOTOR_GRANDE, MOTOR_CHICO), PANELES_MOTOR):
            r, largo = cfg["r"], cfg["largo"]
            yc = y_de(cfg["s"]) - centro.y
            dx = mate("SUBTRACT", absx, cfg["x"])
            dz = mate("SUBTRACT", pz, cfg["z"] - centro.z)
            radio = mate("SQRT", mate("ADD", mate("MULTIPLY", dx, dx), mate("MULTIPLY", dz, dz)))
            arco = mate("MULTIPLY", mate("ARCTAN2", dx, dz), r)
            v = mate("SUBTRACT", py, yc - 0.5 * largo)
            ancho, alto = 2 * pi * r / por_vuelta, largo / anillos      # paneles ENTEROS por vuelta
            uv = N.new("ShaderNodeCombineXYZ")
            pon(uv.inputs[0], arco)
            pon(uv.inputs[1], v)
            lad = N.new("ShaderNodeTexBrick")
            lad.offset = 0.5
            lad.inputs["Scale"].default_value = 1.0
            lad.inputs["Mortar Size"].default_value = 0.5 * JUNTA
            lad.inputs["Mortar Smooth"].default_value = 0.1
            lad.inputs["Brick Width"].default_value = ancho
            lad.inputs["Row Height"].default_value = alto
            L.new(uv.outputs[0], lad.inputs["Vector"])
            motor = mate("MULTIPLY", mate("LESS_THAN", radio, 1.2 * r),
                         mate("LESS_THAN", mate("ABSOLUTE", mate("SUBTRACT", py, yc)), 0.52 * largo))
            junta = mate("MULTIPLY", lad.outputs["Fac"], motor)
            sombra = mate("ADD", sombra, mate("MULTIPLY", junta, 0.75))
            altura = mate("SUBTRACT", altura, junta)
            if TORNILLO > 0.0:
                # un tornillo cada medio panel, pegado al borde de cada anillo
                du = mate("MULTIPLY", mate("SUBTRACT", mate("FRACT", mate("MULTIPLY", arco, 2.0 / ancho)), 0.5),
                          0.5 * ancho)
                dv = mate("MULTIPLY", mate("SUBTRACT", mate("FRACT", mate("MULTIPLY", v, 1.0 / alto)), 0.17),
                          alto)
                dist = mate("SQRT", mate("ADD", mate("MULTIPLY", du, du), mate("MULTIPLY", dv, dv)))
                tornillo = mate("MULTIPLY", mate("LESS_THAN", dist, TORNILLO), motor)
                hueco = mate("MULTIPLY", mate("LESS_THAN", dist, 0.45 * TORNILLO), motor)
                sombra = mate("ADD", sombra, mate("MULTIPLY_ADD", hueco, 0.45, mate("MULTIPLY", tornillo, 0.25)))
                altura = mate("ADD", altura, mate("MULTIPLY_ADD", hueco, -1.2, mate("MULTIPLY", tornillo, 0.7)))
    if mat.name == "Pintura" and GRANO > 0.0:
        grano = mate("SUBTRACT", ruido(GRANO), 0.5)
        sombra = mate("MULTIPLY", grano, 0.16)
        rug_mas = mate("MULTIPLY", grano, 0.20)
        altura = mate("MULTIPLY", grano, GRANO_FUERZA)

    # FILO: donde la normal redondeada del bisel se aparta de la normal de la cara
    geo = N.new("ShaderNodeNewGeometry")
    bisel = N.new("ShaderNodeBevel")
    bisel.samples = 6
    bisel.inputs["Radius"].default_value = FILO_ANCHO
    punto = N.new("ShaderNodeVectorMath")
    punto.operation = "DOT_PRODUCT"
    L.new(bisel.outputs[0], punto.inputs[0])
    L.new(geo.outputs["Normal"], punto.inputs[1])
    filo = mate("MULTIPLY", mate("SUBTRACT", 1.0, punto.outputs["Value"]), 10.0, tope=True)

    # RINCON: oclusion ambiental (1 = abierto)
    oclusion = N.new("ShaderNodeAmbientOcclusion")
    oclusion.samples = 8
    oclusion.inputs["Distance"].default_value = 0.30
    rincon = mate("MULTIPLY", mate("SUBTRACT", 1.0, oclusion.outputs["AO"]), 1.6, tope=True)

    # desgaste = filo roido por el ruido fino + desconchones sueltos (solo la pintura)
    desgaste = mate("MULTIPLY", mate("MULTIPLY", filo, gan), mate("MULTIPLY_ADD", fino, 1.1, 0.3))
    if desc > 0.0:
        suelto = mate("MULTIPLY", mate("GREATER_THAN", medio, 0.70), mate("GREATER_THAN", fino, 0.48))
        desgaste = mate("ADD", desgaste, mate("MULTIPLY", suelto, desc))
    desgaste = mate("MINIMUM", desgaste, 1.0)

    # mugre: oscurece los rincones y mancha a gran escala
    brillo = mate("MULTIPLY", mate("SUBTRACT", 1.0, mate("MULTIPLY", rincon, mugre)),
                  mate("MULTIPLY_ADD", grande, 0.30, 0.70), tope=True)
    brillo = mate("MULTIPLY", brillo, mate("SUBTRACT", 1.0, sombra), tope=True)
    sucio = mezcla_color(brillo, (0.0, 0.0, 0.0, 1.0), pintado)
    rug_sucia = mate("ADD", mate("MULTIPLY_ADD", rincon, 0.25 * min(1.0, mugre * 2.0), rug),
                     mate("MULTIPLY_ADD", grande, 0.20, -0.10), tope=True)
    rug_sucia = mate("ADD", rug_sucia, rug_mas, tope=True)

    combinar = N.new("ShaderNodeCombineColor")
    combinar.inputs[0].default_value = 1.0
    pon(combinar.inputs[1], mezcla(desgaste, rug_sucia, r_filo))
    pon(combinar.inputs[2], mezcla(desgaste, metal, m_filo))

    # normal horneada: el bisel que el asset de juego ya no tiene en la malla
    bisel_n = N.new("ShaderNodeBevel")
    bisel_n.samples = 8
    bisel_n.inputs["Radius"].default_value = BISEL_HORNEADO

    emision = N.new("ShaderNodeEmission")
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    relieve = N.new("ShaderNodeBump")
    relieve.inputs["Strength"].default_value = 1.0
    relieve.inputs["Distance"].default_value = RELIEVE
    pon(relieve.inputs["Height"], altura)
    L.new(bisel_n.outputs[0], relieve.inputs["Normal"])
    L.new(relieve.outputs[0], bsdf.inputs["Normal"])
    salida = N.new("ShaderNodeOutputMaterial")
    imagen = N.new("ShaderNodeTexImage")
    N.active = imagen
    emis = (mezcla_color(fino, rgba(EMISION_COLORES[0]), rgba(EMISION_COLORES[1]))
            if mat.name == "Emision" else (0.0, 0.0, 0.0, 1.0))
    return {"base_color": mezcla_color(desgaste, sucio, rgba(c_filo)),
            "metallic_roughness": combinar.outputs[0], "emissive": emis,
            "_emision": emision, "_bsdf": bsdf, "_salida": salida, "_imagen": imagen, "_links": L}


def _islas(bm, uv):
    from bpy_extras import bmesh_utils
    return bmesh_utils.bmesh_linked_uv_islands(bm, uv)


def _encoger_islas(mallas):
    """Las islas de un material de UV_ENCOGER se reducen: ceden su sitio en el atlas a lo que se ve."""
    for o in mallas:
        nombres = [m.name for m in o.data.materials]
        bm = bmesh.new()
        bm.from_mesh(o.data)
        uv = bm.loops.layers.uv.active
        for isla in _islas(bm, uv):
            k = max(UV_ENCOGER.get(nombres[f.material_index], 1.0) for f in isla)
            if k >= 1.0:
                continue
            for f in isla:
                for l in f.loops:
                    l[uv].uv *= k
        bm.to_mesh(o.data)
        bm.free()


def _emparejar_espejo(mallas, centro):
    """Caras que pueden tomar las UV de otra identica: la mitad izquierda del cuerpo (su reflejo
    en X) y las helices repetidas. Devuelve (objeto, cara, donante_objeto, cara_donante, mapa).

    Quedan fuera, con UV propias: lo que cruza el plano de simetria, lo que no tiene pareja y la
    zona del numero de casco (reflejado se leeria al reves).
    """
    from mathutils import kdtree
    parejas = []

    def casar(receptor, donante, mapa, filtro):
        dm = donante.data
        arbol = kdtree.KDTree(len(dm.polygons))
        for q in dm.polygons:
            arbol.insert(q.center, q.index)
        arbol.balance()
        for q in receptor.data.polygons:
            if not filtro(q):
                continue
            co, idx, dist = arbol.find(mapa(q.center))
            d = dm.polygons[idx]
            if (dist > 1e-3 or idx == q.index and donante is receptor
                    or len(d.vertices) != len(q.vertices) or d.material_index != q.material_index
                    or abs(d.area - q.area) > 1e-4 * max(1.0, q.area)):
                continue
            parejas.append((receptor, q.index, donante, idx, mapa))

    cuerpo = [o for o in mallas if not o.name.startswith("Helice")][0]
    nombres = [m.name for m in cuerpo.data.materials]
    cfg = MOTOR_GRANDE

    def en_calca(q):        # la capota del motor grande, donde va el numero
        if nombres[q.material_index] != "Pintura" or not CALCA_TEXTO:
            return False
        dx = abs(q.center.x + centro.x) - cfg["x"]
        dz = q.center.z + centro.z - cfg["z"]
        return (dx * dx + dz * dz) ** 0.5 < 1.3 * cfg["r"]

    espejo = lambda c: Vector((-c.x - 2 * centro.x, c.y, c.z))
    casar(cuerpo, cuerpo, espejo, lambda q: q.center.x + centro.x < -1e-3 and not en_calca(q))
    helices = {o.name: o for o in mallas if o.name.startswith("Helice")}
    for nombre, o in helices.items():
        if nombre.endswith("_I") and nombre[:-2] + "_D" in helices:
            casar(o, helices[nombre[:-2] + "_D"], lambda c: c, lambda q: True)
    return parejas


def _copiar_uv(parejas):
    for o in {id(p[0]): p[0] for p in parejas}.values():
        for q in o.data.polygons:
            q.hide = False
    sin = 0
    for o, f, d, g, mapa in parejas:
        me, dm = o.data, d.data
        uv, duv = me.uv_layers.active.data, dm.uv_layers.active.data
        q, dq = me.polygons[f], dm.polygons[g]
        for li in q.loop_indices:
            destino = mapa(me.vertices[me.loops[li].vertex_index].co)
            mejor = min(dq.loop_indices,
                        key=lambda lj: (dm.vertices[dm.loops[lj].vertex_index].co - destino).length)
            if (dm.vertices[dm.loops[mejor].vertex_index].co - destino).length > 1e-3:
                sin += 1
            uv[li].uv = duv[mejor].uv
    print("UV en espejo: %d caras toman las UV de su pareja (%d esquinas sin casar)" % (len(parejas), sin))
    if sin:
        raise RuntimeError("UV en espejo: %d esquinas sin pareja" % sin)


def _medir_uv(mallas):
    area, area3, islas = 0.0, 0.0, 0
    for o in mallas:
        nombres = [m.name for m in o.data.materials]
        bm = bmesh.new()
        bm.from_mesh(o.data)
        uv = bm.loops.layers.uv.active
        for f in bm.faces:
            if UV_ENCOGER.get(nombres[f.material_index], 1.0) < 1.0:
                continue            # la densidad se mide sobre lo que NO se encogio
            q = [l[uv].uv for l in f.loops]
            area += abs(sum(q[i].x * q[i - 1].y - q[i - 1].x * q[i].y for i in range(len(q)))) / 2
            area3 += f.calc_area()
        islas += len(_islas(bm, uv))
        bm.free()
    return "islas UV   %d\ndensidad   %.0f px por unidad (sin lo encogido)" % (
        islas, TEX_LADO * (area / area3) ** 0.5)


def texturizar(mallas, salida, centro):
    """UV de todas las mallas en UN atlas, cuatro mapas horneados y un solo material final."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = TEX_MUESTRAS
    sc.cycles.use_denoising = False

    # 1. UV: proyeccion por angulo sobre todas las mallas a la vez (comparten el atlas)
    for o in bpy.data.objects:
        o.select_set(o in mallas)
    bpy.context.view_layer.objects.active = mallas[0]
    parejas = _emparejar_espejo(mallas, centro) if UV_ESPEJO else []
    for _o, f, _d, _g, _m in parejas:
        o_me = _o.data
        o_me.polygons[f].hide = True          # lo oculto no se despliega ni se empaqueta
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=radians(UV_ANGULO), island_margin=0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    _encoger_islas(mallas)
    # el empaquetado de smart_project deja el atlas a un tercio; se reempaqueta por la forma
    # real de cada isla, con giro libre
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="ANY", margin=TEX_ISLA, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    _copiar_uv(parejas)
    informe = _medir_uv(mallas)
    print(informe)
    if os.environ.get("UV_SOLO") == "1":
        sys.exit(0)

    # 2. materiales procedurales y horneado, pase por pase
    calca = _imagen_texto(CALCA_TEXTO) if CALCA_TEXTO else None
    arboles = {m.name: _nodos_desgaste(m, centro, calca)
               for m in bpy.data.materials if m.name in DESGASTE}
    imagenes = {}
    for pase, tipo, espacio, relleno in (
            ("base_color", "EMIT", "sRGB", (0.1, 0.1, 0.1, 1.0)),
            ("metallic_roughness", "EMIT", "Non-Color", (1.0, 0.6, 0.0, 1.0)),
            ("emissive", "EMIT", "sRGB", (0.0, 0.0, 0.0, 1.0)),
            ("normal", "NORMAL", "Non-Color", (0.5, 0.5, 1.0, 1.0))):
        # el nombre de la imagen es el sufijo del archivo que Godot extrae: tabano_<pase>.jpg
        img = bpy.data.images.new(pase, TEX_LADO, TEX_LADO, alpha=False)
        img.generated_color = relleno
        img.colorspace_settings.name = espacio
        imagenes[pase] = img
        for a in arboles.values():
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
                entrada.default_value = a[pase]
            L.new(a["_emision"].outputs[0], a["_salida"].inputs[0])
        for o in mallas:
            for otro in bpy.data.objects:
                otro.select_set(otro is o)
            bpy.context.view_layer.objects.active = o
            if tipo == "NORMAL":
                bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=TEX_MARGEN,
                                    use_clear=False)
            else:
                bpy.ops.object.bake(type="EMIT", margin=TEX_MARGEN, use_clear=False)
        # el exportador glTF nombra la imagen por su ARCHIVO, y Godot la extrae como
        # <glb>_<archivo>: con "base_color.png" sale tabano_base_color.jpg, como la Phoenix
        img.filepath_raw = os.path.join(salida, "texturas", "%s.png" % pase)
        img.file_format = "PNG"
        os.makedirs(os.path.dirname(img.filepath_raw), exist_ok=True)
        img.save()
        print("horneado", pase)

    # 3. un solo material con los cuatro mapas
    final = bpy.data.materials.new("Tabano")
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
    for o in mallas:
        for p in o.data.polygons:
            p.material_index = 0
        o.data.materials.clear()
        o.data.materials.append(final)
    return informe


main()
