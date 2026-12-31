"""Manta-04: NAVE con TRES DISENOS (base, fuego y polar) sobre la MISMA geometria, modelada por codigo.
Cuerpo de manta con dos cristales a los lados de un lomo, cupula octogonal, dos motores elevados a popa,
dos brazos traseros con rotor, y dos alas cortas a proa con gondola de canones.

  DISENO=base  blender --background --factory-startup --python tools/manta-volumenes.py -- source/3d-models/procedural/manta-04
  DISENO=fuego ...      DISENO=polar ...
  SIN_TEXTURA=1 ...   # solo la forma, renders en <diseno>/renders-forma/

Cada diseno sale en su carpeta (<salida>/<diseno>/): glb, texturas, renders y reporte. La malla es identica en
los tres: solo cambia la pintura (tabla DISENOS). Ejes: proa hacia +Y, alto en Z. Marcadores para el
cliente: tobera_1 / tobera_2 (popa de cada motor) y canon_izq / canon_der (punta de las gondolas).
Diales documentados en el README de arte.
"""
import bpy
import bmesh
import numpy as np
import os
import sys
from math import cos, pi, radians, sin, sqrt
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"
DISENO = os.environ.get("DISENO", "base")

# ----------------------------------------------------------------- diales de forma
# el cuerpo, de proa a popa: (y, medio ancho, z de abajo, z de arriba)
CUERPO = [(0.600, 0.035, -0.020, 0.020), (0.540, 0.100, -0.040, 0.040), (0.420, 0.190, -0.055, 0.062),
          (0.260, 0.235, -0.060, 0.075), (0.100, 0.210, -0.060, 0.080), (-0.020, 0.150, -0.050, 0.070),
          (-0.080, 0.100, -0.040, 0.050)]
CUERPO_ANILLOS = 13
CUERPO_LADOS = 24
CUERPO_CUADRA = 0.90        # exponente de la seccion: 1 = elipse, menos = mas cuadrada
# el sensor de proa: tornos sobre el eje +Y. Perfil (radio, avance)
SENSOR = (0.600, 0.000)
SENSOR_ARO = [(0.036, -0.020), (0.036, 0.012), (0.025, 0.020)]
SENSOR_LENTE = [(0.023, 0.016), (0.015, 0.030), (0.003, 0.034)]
# la cupula: tornos verticales de 8 lados. Perfil (radio, z)
CUPULA = (0.000, 0.100)
CUPULA_BASE = [(0.088, 0.050), (0.088, 0.086), (0.073, 0.093)]
CUPULA_CRISTAL = [(0.071, 0.089), (0.049, 0.126)]
CUPULA_TAPA = [(0.049, 0.126), (0.040, 0.134), (0.003, 0.136)]
# los motores: cajas a lo largo de Y. Secciones (y, medio ancho, z de abajo, z de arriba, chaflan)
MOTOR_X = 0.068
MOTOR = [(0.045, 0.030, 0.085, 0.135, 0.010), (0.020, 0.048, 0.068, 0.152, 0.012), (-0.200, 0.048, 0.068, 0.152, 0.012),
         (-0.205, 0.058, 0.058, 0.166, 0.014), (-0.400, 0.058, 0.058, 0.166, 0.014), (-0.415, 0.046, 0.070, 0.154, 0.012)]
MOTOR_TAPA = -0.2025        # de aqui a popa el motor lleva el color de acento
PILON = [(0.020, 0.100, 0.030, 0.075, 0.010), (-0.160, 0.100, 0.030, 0.075, 0.010)]
TUBOS = ((-0.040, 0.160), (-0.100, 0.160))      # los tubos de bronce que cruzan entre motores: (y, z)
TUBO = (0.012, 0.022)       # medio ancho y grueso
# los brazos de los rotores: de donde a donde (x, y), medio ancho en cada extremo, grueso
BRAZO = ((0.110, 0.120), (0.300, -0.400), 0.080, 0.032, 0.030)
ROTOR_RADIO = 0.100         # del centro del rotor a la punta del brazo
ROTOR_ARO = [(0.076, -0.022), (0.100, -0.026), (0.104, 0.000), (0.100, 0.030), (0.076, 0.026), (0.076, -0.022)]
ROTOR_DISCO = [(0.003, -0.006), (0.078, -0.006), (0.078, 0.004), (0.022, 0.004), (0.016, 0.022), (0.003, 0.030)]
ROTOR_LADOS = 16
# las alas de proa y sus gondolas
ALA = ((0.150, 0.400), (0.330, 0.390), 0.060, 0.045, 0.022)
ALA_Z = -0.020
GONDOLA_X = 0.345
GONDOLA = [(0.475, 0.036, -0.075, -0.020, 0.010), (0.460, 0.050, -0.082, -0.012, 0.012),
           (0.330, 0.050, -0.082, -0.012, 0.012), (0.310, 0.038, -0.072, -0.020, 0.010)]
GONDOLA_PLACA = [(0.440, 0.030, -0.014, -0.002, 0.006), (0.350, 0.030, -0.014, -0.002, 0.006)]
CANON = [(0.535, 0.009, -0.058, -0.040, 0.003), (0.470, 0.009, -0.058, -0.040, 0.003)]
CANON_APARTA = 0.017        # cada canon, a un lado del centro de la gondola

M_CASCO, M_CRISTAL, M_METAL, M_OSCURO, M_COLOR, M_MOTOR, M_ROTOR, M_LUZ, M_BRONCE = range(9)
SUELTO = 2.0    # valor de fu de las piezas de metal que NO son viga (las vigas llevan fu de -1 a 1)


# ----------------------------------------------------------------- primitivas
def curva(tabla, y):
    """Interpola una tabla (y, ...) ordenada de proa a popa con Catmull-Rom."""
    n = len(tabla)
    for k in range(n - 1):
        if tabla[k][0] >= y >= tabla[k + 1][0]:
            break
    p0, p1, p2, p3 = tabla[max(k - 1, 0)], tabla[k], tabla[k + 1], tabla[min(k + 2, n - 1)]
    t = (y - p1[0]) / (p2[0] - p1[0])
    return [0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3)
            for a, b, c, d in zip(p0[1:], p1[1:], p2[1:], p3[1:])]


def potencia(v, e):
    return (1 if v >= 0 else -1) * abs(v) ** e


def octagono(a, b, c):
    """Las 8 esquinas (da, db) de un rectangulo de medio lado a x b con chaflan c."""
    return [(a - c, b), (-(a - c), b), (-a, b - c), (-a, -(b - c)), (-(a - c), -b), (a - c, -b), (a, -(b - c)), (a, b - c)]


def loft(bm, C, mat, anillos, tapas=(True, True)):
    """anillos: listas de (punto, fu, fv) con el mismo numero de esquinas. tapas = si cierra cada extremo."""
    filas = []
    for anillo in anillos:
        fila = []
        for p, fu, fv in anillo:
            vt = bm.verts.new(p)
            vt[C["fu"]], vt[C["fv"]] = fu, fv
            fila.append(vt)
        filas.append(fila)
    n = len(filas[0])
    for j in range(len(filas) - 1):
        for i in range(n):
            i2 = (i + 1) % n
            bm.faces.new((filas[j][i], filas[j][i2], filas[j + 1][i2], filas[j + 1][i])).material_index = mat
    if tapas[0]:
        bm.faces.new(filas[0][::-1]).material_index = mat
    if tapas[1]:
        bm.faces.new(filas[-1]).material_index = mat


def torno_y(bm, C, mat, centro, perfil, lados):
    """perfil (radio, avance) girado alrededor del eje Y, hacia proa. centro = (y, z)."""
    n = len(perfil) - 1
    loft(bm, C, mat, [[(Vector((r * cos(2 * pi * i / lados), centro[0] + d, centro[1] + r * sin(2 * pi * i / lados))),
                        i / lados, j / n) for i in range(lados)] for j, (r, d) in enumerate(perfil)])


def torno_z(bm, C, mat, centro, perfil, lados, tapas=(True, True), giro=0.0):
    """perfil (radio, z) girado alrededor del eje vertical. centro = (x, y). fu = vuelta, fv = avance."""
    n = len(perfil) - 1
    loft(bm, C, mat, [[(Vector((centro[0] + r * cos(giro + 2 * pi * i / lados), centro[1] + r * sin(giro + 2 * pi * i / lados), z)),
                        i / lados, j / n) for i in range(lados)] for j, (r, z) in enumerate(perfil)], tapas)


def caja_y(bm, C, mat, cx, secciones, fu=None):
    """Caja a lo largo de Y: secciones (y, medio ancho, z de abajo, z de arriba, chaflan). fu = posicion a lo
    ancho (-1..1) salvo que se fije."""
    n = len(secciones) - 1
    loft(bm, C, mat, [[(Vector((cx + dx, y, (z0 + z1) / 2 + dz)), dx / a if fu is None else fu, j / n)
                       for dx, dz in octagono(a, (z1 - z0) / 2, c)] for j, (y, a, z0, z1, c) in enumerate(secciones)])


def viga(bm, C, mat, p0, p1, a0, a1, grueso, z, fu=None):
    """Viga plana de p0 a p1 (x, y): medio ancho a0 -> a1. fu = -1..1 a lo ancho, fv = 0..1 a lo largo."""
    p0, p1 = Vector((p0[0], p0[1], z)), Vector((p1[0], p1[1], z))
    d = (p1 - p0).normalized()
    lado, alto = Vector((-d.y, d.x, 0.0)), Vector((0.0, 0.0, grueso / 2))
    pasos = 3
    loft(bm, C, mat, [[(p0 + (p1 - p0) * (k / pasos) + lado * (sl * (a0 + (a1 - a0) * k / pasos)) + alto * sz,
                        sl if fu is None else fu, k / pasos) for sl, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
                      for k in range(pasos + 1)])


def construir():
    bm = bmesh.new()
    # atributos para la pintura (se borran antes de exportar). En el cuerpo: fu = |x| / medio ancho (0 = lomo,
    # 1 = canto), fv = eslora (0 = popa, 1 = proa). En las vigas: fu = -1..1 a lo ancho, fv = 0..1 a lo largo.
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv")}
    y0, y1 = CUERPO[0][0], CUERPO[-1][0]
    anillos = []
    for k in range(CUERPO_ANILLOS):
        y = y0 + (y1 - y0) * k / (CUERPO_ANILLOS - 1)
        w, zb, zt = curva(CUERPO, y)
        anillo = []
        for i in range(CUERPO_LADOS):
            a = 2 * pi * i / CUERPO_LADOS
            s = sin(a)
            x = w * potencia(cos(a), CUERPO_CUADRA)
            anillo.append((Vector((x, y, (zt if s >= 0 else -zb) * potencia(s, CUERPO_CUADRA))), abs(x) / w, (y - y1) / (y0 - y1)))
        anillos.append(anillo)
    loft(bm, C, M_CASCO, anillos)
    torno_y(bm, C, M_METAL, SENSOR, SENSOR_ARO, 12)
    torno_y(bm, C, M_LUZ, SENSOR, SENSOR_LENTE, 12)
    torno_z(bm, C, M_METAL, CUPULA, CUPULA_BASE, 8, giro=pi / 8)
    torno_z(bm, C, M_CRISTAL, CUPULA, CUPULA_CRISTAL, 8, giro=pi / 8)
    torno_z(bm, C, M_METAL, CUPULA, CUPULA_TAPA, 8, giro=pi / 8)
    caja_y(bm, C, M_OSCURO, 0.0, PILON)
    for y, z in TUBOS:
        viga(bm, C, M_BRONCE, (-MOTOR_X, y), (MOTOR_X, y), TUBO[0], TUBO[0], TUBO[1], z)
    for lado in (1, -1):
        caja_y(bm, C, M_MOTOR, lado * MOTOR_X, MOTOR)
        (bx0, by0), (bx1, by1), a0, a1, grueso = BRAZO
        viga(bm, C, M_METAL, (lado * bx0, by0), (lado * bx1, by1), a0, a1, grueso, 0.0)
        d = Vector((bx1 - bx0, by1 - by0)).normalized() * ROTOR_RADIO
        rotor = (lado * (bx1 + d.x), by1 + d.y)
        torno_z(bm, C, M_METAL, rotor, ROTOR_ARO, ROTOR_LADOS, tapas=(False, False))
        torno_z(bm, C, M_ROTOR, rotor, ROTOR_DISCO, ROTOR_LADOS)
        (ax0, ay0), (ax1, ay1), a0, a1, grueso = ALA
        viga(bm, C, M_METAL, (lado * ax0, ay0), (lado * ax1, ay1), a0, a1, grueso, ALA_Z, fu=SUELTO)
        caja_y(bm, C, M_COLOR, lado * GONDOLA_X, GONDOLA)
        caja_y(bm, C, M_METAL, lado * GONDOLA_X, GONDOLA_PLACA, fu=SUELTO)
        for t in (-1, 1):
            caja_y(bm, C, M_OSCURO, lado * GONDOLA_X + t * CANON_APARTA, CANON)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("Manta")
    bm.to_mesh(me)
    bm.free()
    for nombre, color, metal, rugoso in (("Casco", (0.45, 0.47, 0.50), 0.3, 0.45), ("Cristal", (0.03, 0.08, 0.20), 0.0, 0.15),
                                         ("Metal", (0.40, 0.42, 0.45), 0.3, 0.45), ("Oscuro", (0.05, 0.05, 0.055), 0.4, 0.5),
                                         ("Color", (0.15, 0.30, 0.05), 0.1, 0.5), ("Motor", (0.06, 0.06, 0.065), 0.4, 0.5),
                                         ("Rotor", (0.10, 0.10, 0.11), 0.4, 0.5), ("Luz", (0.1, 0.4, 1.0), 0.0, 0.3),
                                         ("Bronce", (0.30, 0.18, 0.06), 0.5, 0.4)):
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
    ob = bpy.data.objects.new("Manta", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def marcadores():
    """(nombre, posicion, ancho) de los nodos vacios que lee el cliente."""
    y, a, z0, z1, _ = MOTOR[-1]
    return [("tobera_1", (-MOTOR_X, y, (z0 + z1) / 2), 2 * a), ("tobera_2", (MOTOR_X, y, (z0 + z1) / 2), 2 * a),
            ("canon_izq", (-GONDOLA_X, CANON[0][0], (CANON[0][2] + CANON[0][3]) / 2), 0.04),
            ("canon_der", (GONDOLA_X, CANON[0][0], (CANON[0][2] + CANON[0][3]) / 2), 0.04)]


# ----------------------------------------------------------------- texturas
# Los colores se calibran con la luz del JUEGO: el ambiente es calido y le suma rojo a todo, y el metal alto
# se apaga (sin reflejos). Por eso los grises van frios y con poco metal.
TEX_LADO = 1024
TEX_SUPER = 2               # se hornea a TEX_LADO x TEX_SUPER y se reduce promediando: bordes limpios, sin dientes
TEX_PESO = ((0.30, 1.00), (-0.30, 0.80), (-9.0, 0.35))   # (normal z minima de la isla, escala de su UV): lo que
                            # mira arriba se lleva la textura; la panza, que no se ve, casi nada
GRANO = 0.03                # fuerza del grano fino de la chapa en el relieve (alto = ruido que empana el dibujo)
TEX_MUESTRAS = 8
TEX_MARGEN = 3
TEX_ISLA = 0.004
RELIEVE = 0.006

PLATA = ((0.200, 0.320, 0.380), (0.360, 0.540, 0.620))
CARBON = ((0.016, 0.020, 0.026), (0.050, 0.060, 0.072))
# Lo UNICO que cambia entre disenos. casco = (sombra, claro); acento; cristal = (fondo, faceta, cuanto emite);
# luz = color de lo que emite; rotor = cuanto emite el aro de luz del rotor; patron = el dibujo del casco;
# acento2 = segundo tono del acento, en manchas (camuflaje); filete = la linea fina que bordea cristales y
# paneles; tapa = el dibujo de la tapa de los motores (lisa, galon, banda); gondola = lisa, degradado o raya.
DISENOS = {
    # base: SOLO METALES (pedido el 31-dic-2026): sin color de acento, el "acento" es acero oscuro
    "base": dict(casco=PLATA, acento=(0.085, 0.125, 0.150), acento2=None,
                 cristal=((0.015, 0.028, 0.042), (0.060, 0.100, 0.135), 0.0),
                 luz=(0.550, 0.800, 1.000), rotor=0.0, patron="franjas", filete=None, tapa="lisa", gondola="lisa"),
    "fuego": dict(casco=CARBON, acento=(0.800, 0.420, 0.000), acento2=None,
                  cristal=((0.140, 0.035, 0.000), (0.420, 0.150, 0.000), 0.35),
                  luz=(1.000, 0.200, 0.000), rotor=1.0, patron="llamas", filete=(0.750, 0.130, 0.000), tapa="galon",
                  gondola="degradado"),
    "polar": dict(casco=PLATA, acento=(0.008, 0.045, 0.200), acento2=(0.020, 0.130, 0.420),
                  cristal=((0.012, 0.050, 0.170), (0.070, 0.200, 0.420), 0.0),
                  luz=(0.000, 0.700, 1.000), rotor=1.0, patron="rosas", filete=(0.550, 0.800, 0.950), tapa="banda",
                  gondola="raya"),
}
D = DISENOS[DISENO]
PANZA = (0.020, 0.024, 0.030)           # la cara de abajo
MARCO = (0.022, 0.026, 0.032)           # el marco oscuro de los cristales
MAQUINA = ((0.012, 0.014, 0.018), (0.050, 0.058, 0.068))    # motores y pilon
BRONCE = ((0.110, 0.055, 0.012), (0.300, 0.170, 0.040))
LLAMA = ((0.550, 0.020, 0.000), (0.900, 0.230, 0.000), (0.950, 0.620, 0.020))   # rojo, naranja, amarillo
# las llamas son LENGUAS: nacen en un origen (la proa en el cuerpo, la raiz en los brazos) y llegan hasta un
# largo que sube y baja en dientes. (largo minimo, lo que anaden las lenguas, lenguas por unidad de ancho)
LLAMA_CASCO = (0.120, 0.520, 12.0)
LLAMA_BRAZO = (0.300, 0.600, 1.5)
LLAMA_RUIDO = (5.0, 1.2)                # escala y fuerza del ruido que tuerce las lenguas
LLAMA_TONOS = (0.30, 0.55, 0.70, 0.95)  # del origen a la punta: amarillo -> naranja (de..a) -> rojo (de..a)
BRASA = (0.400, 0.030, 0.000)           # fuego: las juntas de chapa, encendidas como brasa
BRASA_LUZ = 0.35
FILETE = 0.07                           # grueso del filete que bordea los cristales (en radios del cristal)
PANEL_FILETE = 0.05                     # polar: grueso (en fu) del filete del borde del panel
CAMO = (9.0, 0.55)                      # manchas del segundo tono del acento: escala y umbral del ruido
GALON = (18.0, 0.35)                    # fuego: galones oscuros de la tapa del motor: cuantos por unidad y grueso
BANDA = (-0.335, -0.300)                # polar: la banda clara de la tapa del motor: y de..a
GONDOLA_FUEGO = (0.360, 0.460)          # fuego: la gondola pasa de amarillo a rojo entre estas y
GONDOLA_RAYA = (-0.057, -0.041)         # polar: la raya de luz del costado de la gondola: z de..a
LLAMA_LUZ = 0.30                        # cuanto emiten las llamas
VIDRIO = (0.105, 0.360, 0.085, 0.150)   # cada cristal del cuerpo: centro (|x|, y) y radios (x, y)
VIDRIO_MARCO = 1.22                     # hasta donde llega el marco oscuro (en radios del cristal)
LOMO = 0.034                            # medio ancho del lomo que separa los dos cristales
FACETAS = 9.0                           # escala de las facetas del cristal
PLACAS = 9.0                            # escala de las juntas de chapa
PLACA_LINEA = 0.010
FRANJA_CASCO = (0.050, 0.130, -0.020, 0.200)    # base: la franja de acento del cuerpo: |x| de..a, y de..a
FRANJA_BRAZO = 0.24                     # base: medio ancho (fu) de la franja del brazo
BLOQUE = (0.180, 0.260)                 # fuego: el bloque de acento del lomo: y de..a
PANEL = (0.86, 0.200)                   # polar: el panel azul del cuerpo: hasta que fu y hasta que y
PANEL_BRAZO = 0.70                      # polar: medio ancho (fu) del panel del brazo
ROSA_CASCO = (0.135, 0.045, 0.055)      # polar: la rosa de los vientos del cuerpo: centro (|x|, y) y radio
ROSA_BRAZO = (0.210, -0.150, 0.038)     # polar: la del brazo
ASPAS = 12.0                            # aspas pintadas del rotor
ROTOR_LUZ = (0.40, 0.47)                # el aro de luz del rotor (fv)
MOTOR_LAMPARA = (-0.120, -0.040, 0.095, 0.125)  # la lampara del costado del motor: y de..a, z de..a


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

    def ruido(vector, escala, detalle=3.0, estira=None):
        n = N.new("ShaderNodeTexNoise")
        if estira:
            m = N.new("ShaderNodeVectorMath")
            m.operation = "MULTIPLY"
            L.new(vector, m.inputs[0])
            m.inputs[1].default_value = estira
            vector = m.outputs[0]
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

    def no(f):
        return mate("SUBTRACT", 1.0, f)

    def borde_voronoi(vector, escala):
        n = N.new("ShaderNodeTexVoronoi")
        n.feature = "DISTANCE_TO_EDGE"
        L.new(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = escala
        return n.outputs["Distance"]

    def color_voronoi(vector, escala):
        n = N.new("ShaderNodeTexVoronoi")
        L.new(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = escala
        sep = N.new("ShaderNodeSeparateColor")
        L.new(n.outputs["Color"], sep.inputs[0])
        return sep.outputs[0]

    u, v = atributo("fu"), atributo("fv")
    au = mate("ABSOLUTE", u)
    geo = N.new("ShaderNodeNewGeometry")
    pos, normal = geo.outputs["Position"], geo.outputs["True Normal"]
    pxyz = N.new("ShaderNodeSeparateXYZ")
    L.new(pos, pxyz.inputs[0])
    px, py, pz = pxyz.outputs
    apx = mate("ABSOLUTE", px)
    nxyz = N.new("ShaderNodeSeparateXYZ")
    L.new(normal, nxyz.inputs[0])
    nx, ny, nz = nxyz.outputs
    negro = (0.0, 0.0, 0.0)
    emite, metal, rug, altura = negro, 0.15, 0.5, 0.0
    mugre = rampa(ruido(pos, 6.0, 3.0), 0.25, 0.80)
    grano = ruido(pos, 70.0, 2.0)
    arriba = mate("GREATER_THAN", nz, 0.15)
    casco = mezcla(mate("MULTIPLY_ADD", mugre, 0.7, 0.3), D["casco"][0], D["casco"][1])
    junta = mate("LESS_THAN", borde_voronoi(pos, PLACAS), PLACA_LINEA)

    def acento():
        c = mezcla(mugre, [x * 0.6 for x in D["acento"]], D["acento"])
        if D["acento2"]:
            c = mezcla(mate("GREATER_THAN", ruido(pos, CAMO[0], 2.0), CAMO[1]), c, D["acento2"])
        return c

    def llamas(s, a, d):
        """(mascara, color) de las lenguas de fuego. s = distancia al origen, a = coordenada a lo ancho."""
        tuerce = mate("MULTIPLY", ruido(pos, LLAMA_RUIDO[0], 2.0), LLAMA_RUIDO[1])
        onda = mate("MULTIPLY", mate("ABSOLUTE", mate("SUBTRACT", mate("FRACT", mate("MULTIPLY_ADD", a, d[2], tuerce)), 0.5)), 2.0)
        r = mate("DIVIDE", s, mate("MULTIPLY_ADD", onda, d[1], d[0]))
        t = LLAMA_TONOS
        color = mezcla(rampa(r, t[2], t[3]), mezcla(rampa(r, t[0], t[1]), LLAMA[2], LLAMA[1]), LLAMA[0])
        return mate("LESS_THAN", r, 1.0), color

    def rosa(cx, cy, radio):
        """Rosa de los vientos: dos estrellas de cuatro puntas (astroides), la segunda girada 45 y menor,
        y un aro. Reflejada a los dos lados (usa |x|)."""
        sx, sy = mate("SUBTRACT", apx, cx), mate("SUBTRACT", py, cy)
        a1 = mate("ADD", mate("SQRT", mate("ABSOLUTE", sx)), mate("SQRT", mate("ABSOLUTE", sy)))
        d1 = mate("MULTIPLY", mate("ABSOLUTE", mate("ADD", sx, sy)), 0.7071)
        d2 = mate("MULTIPLY", mate("ABSOLUTE", mate("SUBTRACT", sx, sy)), 0.7071)
        a2 = mate("ADD", mate("SQRT", d1), mate("SQRT", d2))
        lejos = mate("SQRT", mate("ADD", mate("MULTIPLY", sx, sx), mate("MULTIPLY", sy, sy)))
        aro = mate("LESS_THAN", mate("ABSOLUTE", mate("SUBTRACT", lejos, radio * 0.78)), radio * 0.05)
        return o_(mate("LESS_THAN", a1, sqrt(radio)), mate("LESS_THAN", a2, sqrt(radio * 0.5)), aro)

    if mat.name == "Casco":
        ex = mate("DIVIDE", mate("SUBTRACT", apx, VIDRIO[0]), VIDRIO[2])
        ey = mate("DIVIDE", mate("SUBTRACT", py, VIDRIO[1]), VIDRIO[3])
        elipse = mate("ADD", mate("MULTIPLY", ex, ex), mate("MULTIPLY", ey, ey))
        fuera_lomo = mate("GREATER_THAN", apx, LOMO)
        vidrio = y_(arriba, fuera_lomo, mate("LESS_THAN", elipse, 1.0))
        marco = y_(arriba, fuera_lomo, no(vidrio), mate("LESS_THAN", elipse, VIDRIO_MARCO ** 2))
        libre = y_(arriba, no(vidrio), no(marco))
        base = mezcla(junta, casco, D["casco"][0])
        if D["patron"] == "franjas":
            franja = y_(libre, entre(apx, FRANJA_CASCO[0], FRANJA_CASCO[1]), entre(py, FRANJA_CASCO[2], FRANJA_CASCO[3]))
            base = mezcla(franja, base, acento())
        elif D["patron"] == "llamas":
            fuego, color = llamas(mate("SUBTRACT", SENSOR[0], py), apx, LLAMA_CASCO)
            fuego = y_(no(vidrio), no(marco), mate("GREATER_THAN", nz, -0.15), fuego)
            bloque = y_(libre, no(fuera_lomo), entre(py, BLOQUE[0], BLOQUE[1]))
            brasa = y_(junta, libre, no(fuego))
            base = mezcla(brasa, base, BRASA)
            base = mezcla(fuego, base, color)
            base = mezcla(bloque, base, D["acento"])
            emite = mezcla(mate("MULTIPLY", brasa, BRASA_LUZ), negro, BRASA)
            emite = mezcla(mate("MULTIPLY", fuego, LLAMA_LUZ), emite, color)
        else:
            panel = y_(libre, fuera_lomo, mate("LESS_THAN", u, PANEL[0]), mate("LESS_THAN", py, PANEL[1]))
            dibujo = y_(panel, rosa(*ROSA_CASCO))
            base = mezcla(panel, base, acento())
            borde = y_(libre, fuera_lomo, entre(u, PANEL[0], PANEL[0] + PANEL_FILETE), mate("LESS_THAN", py, PANEL[1]))
            base = mezcla(borde, base, D["filete"])
            base = mezcla(dibujo, base, D["casco"][1])
        faceta = color_voronoi(pos, FACETAS)
        base = mezcla(vidrio, base, mezcla(faceta, D["cristal"][0], D["cristal"][1]))
        base = mezcla(marco, base, MARCO)
        if D["filete"]:
            filete = y_(arriba, fuera_lomo, mate("GREATER_THAN", elipse, VIDRIO_MARCO ** 2),
                        mate("LESS_THAN", elipse, (VIDRIO_MARCO + FILETE) ** 2))
            base = mezcla(filete, base, D["filete"])
        base = mezcla(mate("LESS_THAN", nz, -0.15), base, PANZA)
        if D["cristal"][2] > 0.0:
            emite = mezcla(mate("MULTIPLY", vidrio, D["cristal"][2]), emite, mezcla(faceta, D["cristal"][0], D["cristal"][1]))
        rug = mate("MULTIPLY_ADD", vidrio, -0.33, 0.48)
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, GRANO), mate("ADD", junta, marco))
    elif mat.name == "Cristal":         # la cupula: paneles con su marco en cada arista
        arista = mate("LESS_THAN", mate("ABSOLUTE", mate("SUBTRACT", mate("FRACT", mate("MULTIPLY_ADD", u, 8.0, 0.5)), 0.5)), 0.10)
        base = mezcla(arista, mezcla(color_voronoi(pos, FACETAS * 2), D["cristal"][0], D["cristal"][1]), casco)
        if D["cristal"][2] > 0.0:
            emite = mezcla(mate("MULTIPLY", no(arista), D["cristal"][2]), negro, D["cristal"][1])
        rug = 0.18
        altura = mate("MULTIPLY", arista, 0.5)
    elif mat.name == "Metal":           # brazos, alas, aros de rotor, sensor y cupula
        es_viga = y_(mate("LESS_THAN", au, 1.5), mate("GREATER_THAN", nz, 0.5))
        base = mezcla(junta, casco, D["casco"][0])
        if D["patron"] == "franjas":
            base = mezcla(y_(es_viga, mate("LESS_THAN", au, FRANJA_BRAZO)), base, acento())
        elif D["patron"] == "llamas":
            fuego, color = llamas(v, u, LLAMA_BRAZO)
            fuego = y_(es_viga, fuego)
            base = mezcla(fuego, base, color)
            emite = mezcla(mate("MULTIPLY", fuego, LLAMA_LUZ), negro, color)
        else:
            panel = y_(es_viga, mate("LESS_THAN", au, PANEL_BRAZO))
            base = mezcla(panel, base, acento())
            base = mezcla(y_(es_viga, entre(au, PANEL_BRAZO, PANEL_BRAZO + 0.12)), base, D["filete"])
            base = mezcla(y_(panel, rosa(*ROSA_BRAZO)), base, D["casco"][1])
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, GRANO), junta)
    elif mat.name == "Oscuro":
        base = mezcla(mugre, MAQUINA[0], MAQUINA[1])
        metal, rug = 0.3, 0.5
    elif mat.name == "Color":           # gondolas
        base = acento()
        if D["gondola"] == "degradado":
            base = mezcla(rampa(py, GONDOLA_FUEGO[0], GONDOLA_FUEGO[1]), base, LLAMA[0])
        elif D["gondola"] == "raya":
            raya = y_(mate("GREATER_THAN", mate("ABSOLUTE", nx), 0.7), entre(pz, GONDOLA_RAYA[0], GONDOLA_RAYA[1]))
            base = mezcla(raya, base, [c * 0.06 for c in D["luz"]])
            emite = mezcla(raya, negro, D["luz"])
        altura = mate("MULTIPLY", grano, GRANO)
    elif mat.name == "Motor":
        tapa = mate("LESS_THAN", py, MOTOR_TAPA)
        costilla = mate("GREATER_THAN", mate("FRACT", mate("MULTIPLY", py, 45.0)), 0.5)
        maquina = mezcla(costilla, MAQUINA[0], MAQUINA[1])
        popa = mate("LESS_THAN", ny, -0.7)
        rejilla = y_(popa, mate("GREATER_THAN", mate("FRACT", mate("MULTIPLY", pz, 55.0)), 0.45), mate("LESS_THAN", au, 0.72))
        lampara = y_(no(tapa), mate("GREATER_THAN", mate("ABSOLUTE", nx), 0.7),
                     entre(py, MOTOR_LAMPARA[0], MOTOR_LAMPARA[1]), entre(pz, MOTOR_LAMPARA[2], MOTOR_LAMPARA[3]))
        base = mezcla(tapa, maquina, acento())
        if D["tapa"] == "galon":
            lejos = mate("ABSOLUTE", mate("SUBTRACT", apx, MOTOR_X))
            galon = y_(tapa, mate("GREATER_THAN", nz, 0.7),
                       mate("LESS_THAN", mate("FRACT", mate("MULTIPLY", mate("ADD", py, lejos), GALON[0])), GALON[1]))
            base = mezcla(galon, base, MAQUINA[0])
        elif D["tapa"] == "banda":
            base = mezcla(y_(tapa, entre(py, BANDA[0], BANDA[1])), base, D["casco"][1])
        base = mezcla(rejilla, base, MAQUINA[0])
        if D["rotor"] > 0.0:
            base = mezcla(lampara, base, [c * 0.06 for c in D["luz"]])
            emite = mezcla(lampara, negro, D["luz"])
        metal = mate("MULTIPLY_ADD", tapa, -0.2, 0.3)
        altura = mate("SUBTRACT", mate("MULTIPLY", y_(no(tapa), costilla), 0.6), rejilla)
    elif mat.name == "Rotor":
        aspa = mate("GREATER_THAN", mate("FRACT", mate("MULTIPLY", u, ASPAS)), 0.5)
        aro = entre(v, ROTOR_LUZ[0], ROTOR_LUZ[1])
        base = mezcla(aspa, MAQUINA[0], MAQUINA[1])
        if D["rotor"] > 0.0:
            base = mezcla(aro, base, [c * 0.06 for c in D["luz"]])
            emite = mezcla(mate("MULTIPLY", aro, D["rotor"]), negro, D["luz"])
        metal, rug = 0.3, 0.45
        altura = mate("MULTIPLY", aspa, 0.6)
    elif mat.name == "Luz":             # la lente del sensor de proa
        base = [c * 0.06 for c in D["luz"]]
        emite = D["luz"]
        rug = 0.25
    else:   # Bronce: los tubos entre motores
        base = mezcla(mugre, BRONCE[0], BRONCE[1])
        metal, rug = 0.3, 0.4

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
    # cada isla se escala segun hacia donde mira (TEX_PESO) ANTES de empaquetar
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.verify()
    padre = list(range(len(bm.faces)))

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    visto = {}
    for f in bm.faces:
        for l in f.loops:
            clave = (l.vert.index, round(l[uv].uv.x, 5), round(l[uv].uv.y, 5))
            if clave in visto:
                padre[raiz(f.index)] = raiz(visto[clave])
            else:
                visto[clave] = f.index
    islas = {}
    for f in bm.faces:
        islas.setdefault(raiz(f.index), []).append(f)
    for caras in islas.values():
        area = sum(f.calc_area() for f in caras) or 1.0
        nz = sum(f.normal.z * f.calc_area() for f in caras) / area
        escala = next(e for minimo, e in TEX_PESO if nz >= minimo)
        lazos = [l for f in caras for l in f.loops]
        centro = sum((l[uv].uv for l in lazos), Vector((0.0, 0.0))) / len(lazos)
        for l in lazos:
            l[uv].uv = centro + (l[uv].uv - centro) * escala
    bmesh.update_edit_mesh(ob.data)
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
        img = bpy.data.images.new(pase, TEX_LADO * TEX_SUPER, TEX_LADO * TEX_SUPER, alpha=False)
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
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=TEX_MARGEN * TEX_SUPER, use_clear=False)
        else:
            bpy.ops.object.bake(type="EMIT", margin=TEX_MARGEN * TEX_SUPER, use_clear=False)
        if TEX_SUPER > 1:
            lado = TEX_LADO * TEX_SUPER
            px = np.empty(lado * lado * 4, dtype=np.float32)
            img.pixels.foreach_get(px)
            px = px.reshape(TEX_LADO, TEX_SUPER, TEX_LADO, TEX_SUPER, 4).mean(axis=(1, 3))
            img.scale(TEX_LADO, TEX_LADO)
            img.pixels.foreach_set(px.astype(np.float32).ravel())
        # el exportador glTF nombra la imagen por su ARCHIVO y Godot la extrae como <glb>_<archivo>
        img.filepath_raw = os.path.join(salida, "texturas", "%s.png" % pase)
        img.file_format = "PNG"
        os.makedirs(os.path.dirname(img.filepath_raw), exist_ok=True)
        img.save()
        print("horneado", pase)

    final = bpy.data.materials.new("Manta")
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
    sc.cycles.samples = 160      # con 24 el brillo de la chapa salia punteado y parecia grano de la textura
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
    p34 = Vector((0.95, 1.40, 1.28))
    for nombre, cam, (rx, ry) in (
            ("tres-cuartos", camara("C34", p34, c - p34, (0, 0, 1), lente=50.0), (1200, 900)),
            ("superior", camara("CSup", (0, 0, 5), (0, 0, -1), (0, 1, 0), orto=1.4), (800, 800)),
            ("inferior", camara("CInf", (0, 0, -5), (0, 0, 1), (0, 1, 0), orto=1.4), (800, 800)),
            ("lateral", camara("CLat", (5, 0, 0), (-1, 0, 0), (0, 0, 1), orto=1.4), (1000, 600)),
            ("frontal", camara("CFro", (0, 5, 0), (0, -1, 0), (0, 0, 1), orto=1.4), (1000, 600))):
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = rx, ry
        sc.render.filepath = os.path.join(carpeta, nombre + ".png")
        bpy.ops.render.render(write_still=True)


# ----------------------------------------------------------------- principal
def main():
    # relativa = sitio fantasma en Blender. Cada diseno, en su carpeta
    salida = os.path.join(os.path.abspath(sys.argv[sys.argv.index("--") + 1]), DISENO)
    os.makedirs(salida, exist_ok=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    ob = construir()
    me = ob.data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    caja = [max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)]
    reporte = "diseno     %s\ntriangulos %d\ncaja       X %.3f  Y %.3f  Z %.3f\n" % (DISENO, tris, *caja)
    if not SIN_TEXTURA:
        texturizar(ob, salida)
        for nombre in ("fu", "fv"):     # si salen como COLOR_0, Godot tine el albedo con ellos
            me.attributes.remove(me.attributes[nombre])
        # el pivote va al centro de la caja (el giro del cliente es sobre el origen); se mueve
        # DESPUES de hornear, y los marcadores con el
        centro = Vector([(max(v.co[i] for v in me.vertices) + min(v.co[i] for v in me.vertices)) / 2
                         for i in range(3)])
        for v in me.vertices:
            v.co -= centro
        marcas = []
        for nombre, p, ancho in marcadores():
            m = bpy.data.objects.new(nombre, None)
            m.location = Vector(p) - centro
            m.scale = (ancho, ancho, ancho)     # el cliente lee el ancho de la boca de la escala del nodo
            bpy.context.scene.collection.objects.link(m)
            marcas.append(m)
        for o in bpy.data.objects:
            o.select_set(o is ob or o in marcas)
        nombre = "manta-04-juego.glb" if DISENO == "base" else "manta-04-%s-juego.glb" % DISENO
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, nombre),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=97)
        for m in marcas:
            bpy.data.objects.remove(m)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
