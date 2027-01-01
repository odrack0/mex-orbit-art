"""Ascua: NAVE con TRES DISENOS (base, fuego y polar) sobre la MISMA geometria, modelada por codigo.
Fuselaje corto con cabina hexagonal, un canon grande bajo la proa, dos motores a popa, dos aletas en V, y
dos HOJAS en media luna que salen de los costados, abrazan la proa y acaban en punta; tras cada hoja, una
placa de ala oscura.

  DISENO=base  blender --background --factory-startup --python tools/ascua-volumenes.py -- source/3d-models/procedural/ascua
  DISENO=fuego ...      DISENO=polar ...

Cada diseno sale en su carpeta (<salida>/<diseno>/): glb, texturas, renders y reporte. La malla es identica en
los tres: solo cambia la pintura (tabla DISENOS). Ejes: proa hacia +Y, alto en Z. Marcadores para el
cliente: tobera_1 / tobera_2 (boca de cada motor) y canon_izq / canon_der (los dos en la boca del canon).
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
# cajas a lo largo de Y: secciones (y, medio ancho, z de abajo, z de arriba, chaflan)
FUSELAJE = [(0.110, 0.045, -0.025, 0.030, 0.012), (0.040, 0.085, -0.045, 0.060, 0.018),
            (-0.080, 0.120, -0.050, 0.075, 0.022), (-0.300, 0.125, -0.050, 0.075, 0.022),
            (-0.380, 0.095, -0.040, 0.070, 0.018)]
CABINA = [(0.035, 0.030, 0.045, 0.065, 0.008), (-0.030, 0.058, 0.060, 0.112, 0.014),
          (-0.150, 0.062, 0.065, 0.120, 0.014), (-0.240, 0.040, 0.065, 0.092, 0.010)]
# los hombros a cada lado del fuselaje (su cara de delante es la toma de aire) y el lomo tras la cabina
HOMBRO_X = 0.150
HOMBRO = [(0.030, 0.030, -0.030, 0.035, 0.010), (-0.040, 0.055, -0.040, 0.050, 0.014),
          (-0.280, 0.055, -0.040, 0.050, 0.014), (-0.340, 0.035, -0.030, 0.040, 0.010)]
LOMO = [(-0.235, 0.035, 0.070, 0.098, 0.008), (-0.370, 0.028, 0.066, 0.088, 0.008)]
# el canon: torno sobre el eje +Y desde (y, z). Perfil (radio, avance)
CANON_EN = (-0.060, -0.075)
CANON = [(0.040, 0.000), (0.055, 0.020), (0.055, 0.140), (0.043, 0.150), (0.043, 0.270), (0.052, 0.280),
         (0.052, 0.340), (0.034, 0.345)]
CANON_LENTE = [(0.034, 0.345), (0.030, 0.335), (0.003, 0.335)]
# los motores: tornos hacia popa desde (y, z), a MOTOR_X del centro
MOTOR_X = 0.068
MOTOR_EN = (-0.330, 0.015)
MOTOR = [(0.050, 0.000), (0.062, 0.020), (0.062, 0.100), (0.070, 0.110), (0.070, 0.170), (0.060, 0.190)]
MOTOR_DENTRO = [(0.052, 0.190), (0.046, 0.100), (0.003, 0.100)]
# las hojas: un arco de circulo visto desde arriba, con centro delante del fuselaje
HOJA_CENTRO = 0.330         # y del centro del arco
HOJA_RADIO = 0.385
HOJA_ARCO = (-80.0, 80.0)   # grados: de la raiz (atras, junto al fuselaje) a la punta (delante)
HOJA_TRAMOS = 7             # placas de blindaje a lo largo de la hoja, escalonadas como escamas
HOJA_PASOS = 3              # anillos por placa
HOJA_ESCALON = 0.55         # cuanto mas gruesa arranca cada placa (y un cuarto de eso, mas ancha)
# la costilla oscura que forra el canto de dentro de la hoja: de que t a que t, medio ancho y alto
COSTILLA = (0.04, 0.72)
COSTILLA_PASOS = 14
COSTILLA_ANCHO = 0.014
COSTILLA_ALTO = 0.030
HOJA_ANCHO = 0.120          # medio ancho en planta
HOJA_GRUESO = 0.032
HOJA_AFILA = 1.8            # como se estrecha hacia la punta (alto = aguanta ancha y afila al final)
HOJA_CAIDA = 0.100          # cuanto baja la punta
# la placa de ala tras cada hoja: esquinas (x, y), altura y grueso
PLACA = [(0.100, 0.020), (0.400, 0.060), (0.520, -0.070), (0.470, -0.370), (0.110, -0.170)]
PLACA_Z = -0.015
PLACA_CAE = 0.10            # cuanto baja la placa por unidad hacia fuera
PLACA_GRUESO = 0.018
# las aletas en V: perfil (y, z), a ALETA_X del centro, cuanto se abren con la altura y grueso
ALETA = [(-0.200, 0.060), (-0.400, 0.060), (-0.470, 0.230), (-0.380, 0.230)]
ALETA_X = 0.085
ALETA_ABRE = 0.45
ALETA_GRUESO = 0.014

M_HOJA, M_PLACA, M_FUS, M_CRISTAL, M_ACERO, M_ALETA, M_LUZ, M_TOBERA, M_COSTILLA = range(9)


# ----------------------------------------------------------------- primitivas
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


def torno_y(bm, C, mat, centro, sentido, perfil, lados, tapas=(True, True)):
    """perfil (radio, avance) girado alrededor de un eje paralelo a Y. centro = (x, y, z)."""
    n = len(perfil) - 1
    loft(bm, C, mat, [[(Vector((centro[0] + r * cos(2 * pi * i / lados), centro[1] + sentido * d,
                                centro[2] + r * sin(2 * pi * i / lados))), i / lados, j / n)
                       for i in range(lados)] for j, (r, d) in enumerate(perfil)], tapas)


def caja_y(bm, C, mat, cx, secciones):
    """Caja a lo largo de Y. fu = posicion a lo ancho (-1..1), fv = 0..1 a lo largo."""
    n = len(secciones) - 1
    loft(bm, C, mat, [[(Vector((cx + dx, y, (z0 + z1) / 2 + dz)), dx / a, j / n)
                       for dx, dz in octagono(a, (z1 - z0) / 2, c)] for j, (y, a, z0, z1, c) in enumerate(secciones)])


def prisma(bm, C, mat, puntos, grueso):
    """Placa plana: un poligono de puntos coplanares con grueso."""
    n = (puntos[1] - puntos[0]).cross(puntos[2] - puntos[0]).normalized() * (grueso / 2)
    loft(bm, C, mat, [[(p + n, 0.0, 0.0) for p in puntos], [(p - n, 0.0, 1.0) for p in puntos]])


def _arco(lado, t):
    """Centro, direccion hacia fuera, medio ancho y grueso de la hoja en t (0 raiz .. 1 punta)."""
    a = radians(HOJA_ARCO[0] + (HOJA_ARCO[1] - HOJA_ARCO[0]) * t)
    fuera = Vector((lado * cos(a), sin(a), 0.0))
    c = Vector((lado * HOJA_RADIO * cos(a), HOJA_CENTRO + HOJA_RADIO * sin(a), -HOJA_CAIDA * t * t))
    w = max(HOJA_ANCHO * (1 - t ** HOJA_AFILA) * (0.50 + 0.50 * sin(pi * t ** 0.8)), 0.003)
    g = max(HOJA_GRUESO * (1 - t * t), 0.003)
    return c, fuera, w, g


def hoja(bm, C, lado):
    """La hoja en media luna, en placas escalonadas. fu = -1 (canto de dentro) .. 1 (filo de fuera),
    fv = 0 (raiz) .. 1 (punta). La cresta va cargada hacia dentro."""
    arriba = Vector((0.0, 0.0, 1.0))
    anillos = []
    for placa in range(HOJA_TRAMOS):
        for k in range(HOJA_PASOS + 1):
            t = (placa + k / HOJA_PASOS) / HOJA_TRAMOS
            c, fuera, w, g = _arco(lado, t)
            e = HOJA_ESCALON * (1 - k / HOJA_PASOS) * (1 - t)      # cada placa arranca gruesa; hacia la punta, menos
            w, g = w * (1 + e * 0.25), g * (1 + e)
            anillos.append([(c - fuera * w, -1.0, t), (c - fuera * (w * 0.45) + arriba * g, -0.45, t),
                            (c + fuera * w, 1.0, t), (c - arriba * (g * 0.5), 0.0, t)])
    loft(bm, C, M_HOJA, anillos)
    anillos = []
    for k in range(COSTILLA_PASOS + 1):
        f = k / COSTILLA_PASOS
        c, fuera, w, g = _arco(lado, COSTILLA[0] + (COSTILLA[1] - COSTILLA[0]) * f)
        p = c - fuera * (w * (1 + HOJA_ESCALON * 0.25) + COSTILLA_ANCHO * 0.5)
        a, h = fuera * COSTILLA_ANCHO, arriba * (COSTILLA_ALTO / 2)
        anillos.append([(p - a + h, -1.0, f), (p + a + h, 1.0, f), (p + a - h, 1.0, f), (p - a - h, -1.0, f)])
    loft(bm, C, M_COSTILLA, anillos)


def construir():
    bm = bmesh.new()
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv")}     # para la pintura; se borran al exportar
    caja_y(bm, C, M_FUS, 0.0, FUSELAJE)
    caja_y(bm, C, M_CRISTAL, 0.0, CABINA)
    caja_y(bm, C, M_FUS, 0.0, LOMO)
    torno_y(bm, C, M_ACERO, (0.0, CANON_EN[0], CANON_EN[1]), 1, CANON, 10)
    torno_y(bm, C, M_LUZ, (0.0, CANON_EN[0], CANON_EN[1]), 1, CANON_LENTE, 10)
    for lado in (1, -1):
        motor = (lado * MOTOR_X, MOTOR_EN[0], MOTOR_EN[1])
        torno_y(bm, C, M_ACERO, motor, -1, MOTOR, 12, (True, False))
        torno_y(bm, C, M_TOBERA, motor, -1, MOTOR_DENTRO, 12, (False, True))
        hoja(bm, C, lado)
        caja_y(bm, C, M_FUS, lado * HOMBRO_X, HOMBRO)
        prisma(bm, C, M_PLACA, [Vector((lado * x, y, PLACA_Z - (x - PLACA[0][0]) * PLACA_CAE)) for x, y in PLACA],
               PLACA_GRUESO)
        prisma(bm, C, M_ALETA, [Vector((lado * (ALETA_X + (z - ALETA[0][1]) * ALETA_ABRE), y, z)) for y, z in ALETA],
               ALETA_GRUESO)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("Ascua")
    bm.to_mesh(me)
    bm.free()
    for nombre, color in (("Hoja", (0.45, 0.47, 0.50)), ("Placa", (0.05, 0.05, 0.06)), ("Fuselaje", (0.25, 0.27, 0.30)),
                          ("Cristal", (0.02, 0.03, 0.05)), ("Acero", (0.10, 0.10, 0.11)), ("Aleta", (0.30, 0.32, 0.35)),
                          ("Luz", (0.1, 0.4, 1.0)), ("Tobera", (0.03, 0.03, 0.03)), ("Costilla", (0.04, 0.04, 0.05))):
        m = bpy.data.materials.new(nombre)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1.0)
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=radians(38.0))
    ob = bpy.data.objects.new("Ascua", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def marcadores():
    """(nombre, posicion, ancho) de los nodos vacios que lee el cliente."""
    y = MOTOR_EN[0] - MOTOR[-1][1]
    boca = (CANON_EN[0] + CANON[-1][1], CANON_EN[1])
    return [("tobera_1", (-MOTOR_X, y, MOTOR_EN[1]), 2 * MOTOR_DENTRO[0][0]), ("tobera_2", (MOTOR_X, y, MOTOR_EN[1]), 2 * MOTOR_DENTRO[0][0]),
            ("canon_izq", (-0.012, boca[0], boca[1]), 0.04), ("canon_der", (0.012, boca[0], boca[1]), 0.04)]


# ----------------------------------------------------------------- texturas
# Los colores se calibran con la luz del JUEGO: el ambiente es calido y le suma rojo a todo (la plata de la
# Manta salio rosada), y el metal alto se apaga. Por eso los grises van MUY frios y con poco metal.
TEX_LADO = 1024
TEX_SUPER = 2               # se hornea a TEX_LADO x TEX_SUPER y se reduce promediando
TEX_MUESTRAS = 8
TEX_MARGEN = 3
TEX_ISLA = 0.004
TEX_PESO = ((0.30, 1.00), (-0.30, 0.80), (-9.0, 0.35))   # (normal z minima de la isla, escala de su UV)
RELIEVE = 0.006
GRANO = 0.03

# Lo UNICO que cambia entre disenos. casco = las hojas; fuselaje; placa = las alas de atras; aleta;
# cristal = (fondo, faceta, cuanto emite); luz = color de lo que emite (None = nada emite); patron = dibujo
# de las placas.
DISENOS = {
    "base": dict(casco=((0.150, 0.285, 0.360), (0.290, 0.500, 0.620)), fuselaje=((0.080, 0.135, 0.170), (0.180, 0.300, 0.370)),
                 placa=((0.018, 0.026, 0.034), (0.055, 0.075, 0.092)), aleta=((0.100, 0.170, 0.210), (0.220, 0.360, 0.440)),
                 cristal=((0.010, 0.018, 0.028), (0.045, 0.075, 0.105), 0.0), luz=None, patron=None),
    "fuego": dict(casco=((0.045, 0.072, 0.092), (0.125, 0.190, 0.235)), fuselaje=((0.026, 0.038, 0.050), (0.085, 0.120, 0.150)),
                  placa=((0.010, 0.012, 0.016), (0.034, 0.040, 0.050)), aleta=((0.020, 0.026, 0.034), (0.060, 0.075, 0.092)),
                  cristal=((0.140, 0.035, 0.000), (0.420, 0.150, 0.000), 0.35), luz=(1.000, 0.250, 0.000), patron="llamas"),
    "polar": dict(casco=((0.200, 0.370, 0.460), (0.380, 0.620, 0.760)), fuselaje=((0.130, 0.240, 0.310), (0.280, 0.480, 0.600)),
                  placa=((0.005, 0.028, 0.130), (0.012, 0.060, 0.250)), aleta=((0.005, 0.028, 0.130), (0.012, 0.060, 0.250)),
                  cristal=((0.012, 0.050, 0.170), (0.070, 0.200, 0.420), 0.0), luz=(0.000, 0.700, 1.000), patron="rosas"),
}
D = DISENOS[DISENO]
PLACAS = 9.0                            # escala de las juntas de chapa
PLACA_LINEA = 0.010
MAQUINA = ((0.012, 0.016, 0.020), (0.055, 0.070, 0.085))    # canon y motores
HOJA_JUNTA = 0.035                      # grueso de la junta entre tramos (en fraccion de tramo)
HOJA_FILO = 0.55                        # desde que fu el filo de fuera va pulido (mas claro)
TIRA = (-0.88, -0.58, 0.10, 0.82)       # la tira del canto de dentro: fu de..a y fv de..a
REMACHE = (0.08, 0.15, 2.5, 0.13)       # remaches tras cada junta: fv de..a dentro de la placa, cuantos a lo ancho y su medio lado
COSTILLA_RANURAS = 26.0                 # ranuras de la costilla de dentro
TIRA_TRAMOS = (7.0, 0.16)               # en cuantos trozos va partida y el hueco entre ellos
LLAMA = ((0.550, 0.020, 0.000), (0.900, 0.230, 0.000), (0.950, 0.620, 0.020))   # rojo, naranja, amarillo
LLAMA_PLACA = (0.100, 0.300, 9.0)      # lenguas de la placa: largo minimo, lo que anaden, lenguas por unidad
LLAMA_RUIDO = (5.0, 1.2)
LLAMA_TONOS = (0.30, 0.55, 0.70, 0.95)
LLAMA_LUZ = 0.30
ROSA = (0.330, -0.140, 0.090)           # polar: la rosa de los vientos de la placa: centro (|x|, y) y radio
FILETE = (0.700, 0.880, 1.000)          # polar: el borde claro de las aletas
FACETAS = 14.0
TOBERA_LUZ = 0.6                        # cuanto del color de luz emite el fondo del motor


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

    def dos(par):
        return mezcla(mate("MULTIPLY_ADD", mugre, 0.7, 0.3), par[0], par[1])

    def luz(mascara, fuerza=1.0):
        """Enciende la mascara con el color de luz del diseno (si lo tiene) y apaga ahi el albedo."""
        nonlocal base, emite
        if D["luz"]:
            base = mezcla(mascara, base, [c * 0.06 for c in D["luz"]])
            emite = mezcla(mate("MULTIPLY", mascara, fuerza), emite, D["luz"])
        else:
            base = mezcla(mascara, base, MAQUINA[0])

    if mat.name == "Hoja":
        tramo = mate("LESS_THAN", mate("FRACT", mate("MULTIPLY", v, HOJA_TRAMOS)), HOJA_JUNTA)
        base = mezcla(mate("GREATER_THAN", u, HOJA_FILO), casco, D["casco"][1])
        en_placa = mate("FRACT", mate("MULTIPLY", v, HOJA_TRAMOS))
        remache = y_(arriba, entre(en_placa, REMACHE[0], REMACHE[1]), mate("GREATER_THAN", u, -0.30),
                     mate("LESS_THAN", mate("ABSOLUTE", mate("SUBTRACT", mate("FRACT", mate("MULTIPLY", u, REMACHE[2])), 0.5)), REMACHE[3]))
        base = mezcla(o_(tramo, remache), base, D["casco"][0])
        base = mezcla(mate("LESS_THAN", nz, -0.15), base, [c * 0.5 for c in D["casco"][0]])
        tira = y_(arriba, entre(u, TIRA[0], TIRA[1]), entre(v, TIRA[2], TIRA[3]),
                  mate("GREATER_THAN", mate("FRACT", mate("MULTIPLY", v, TIRA_TRAMOS[0])), TIRA_TRAMOS[1]))
        luz(tira)
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, GRANO), mate("ADD", tramo, tira))
    elif mat.name == "Placa":
        base = dos(D["placa"])
        cara = mate("GREATER_THAN", nz, 0.5)
        if D["patron"] == "llamas":
            fuego, color = llamas(mate("SUBTRACT", PLACA[1][1], py), apx, LLAMA_PLACA)
            fuego = y_(cara, fuego)
            base = mezcla(fuego, base, color)
            emite = mezcla(mate("MULTIPLY", fuego, LLAMA_LUZ), negro, color)
        elif D["patron"] == "rosas":
            base = mezcla(y_(cara, rosa(*ROSA)), base, D["casco"][1])
        altura = mate("MULTIPLY", grano, GRANO)
    elif mat.name == "Fuselaje":
        costado = mate("GREATER_THAN", mate("ABSOLUTE", nx), 0.7)
        rejilla = y_(costado, entre(v, 0.30, 0.72), mate("GREATER_THAN", mate("FRACT", mate("MULTIPLY", py, 48.0)), 0.5))
        base = mezcla(junta, dos(D["fuselaje"]), D["fuselaje"][0])
        toma = y_(mate("GREATER_THAN", ny, 0.55), mate("GREATER_THAN", apx, 0.105))
        base = mezcla(o_(rejilla, toma), base, MAQUINA[0])
        base = mezcla(mate("LESS_THAN", nz, -0.15), base, MAQUINA[0])
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, GRANO), mate("ADD", junta, rejilla))
    elif mat.name == "Cristal":
        marco = o_(mate("GREATER_THAN", au, 0.80), mate("LESS_THAN", v, 0.06), mate("GREATER_THAN", v, 0.94))
        vidrio = mezcla(color_voronoi(pos, FACETAS), D["cristal"][0], D["cristal"][1])
        base = mezcla(marco, vidrio, D["fuselaje"][0])
        if D["cristal"][2] > 0.0:
            emite = mezcla(mate("MULTIPLY", no(marco), D["cristal"][2]), negro, vidrio)
        rug = 0.18
        altura = mate("MULTIPLY", marco, 0.5)
    elif mat.name == "Acero":           # canon y motores: anillos
        anillo = mate("GREATER_THAN", mate("FRACT", mate("MULTIPLY", py, 42.0)), 0.5)
        base = mezcla(anillo, MAQUINA[0], MAQUINA[1])
        metal, rug = 0.3, 0.45
        altura = mate("MULTIPLY", anillo, 0.5)
    elif mat.name == "Costilla":        # el forro oscuro del canto de dentro de la hoja, con ranuras
        ranura = mate("GREATER_THAN", mate("FRACT", mate("MULTIPLY", v, COSTILLA_RANURAS)), 0.5)
        base = mezcla(ranura, MAQUINA[0], MAQUINA[1])
        metal, rug = 0.3, 0.5
        altura = mate("MULTIPLY", ranura, 0.6)
    elif mat.name == "Aleta":
        base = dos(D["aleta"])
        if D["patron"] == "rosas":
            base = mezcla(mate("GREATER_THAN", pz, ALETA[2][1] - 0.022), base, FILETE)
        elif D["patron"] == "llamas":
            base = mezcla(mate("GREATER_THAN", pz, ALETA[2][1] - 0.022), base, LLAMA[1])
        altura = mate("MULTIPLY", grano, GRANO)
    elif mat.name == "Luz":             # la lente del canon
        base = MAQUINA[0]
        luz(1.0)
        rug = 0.25
    else:   # Tobera: el fondo de los motores
        base = MAQUINA[0]
        luz(1.0, TOBERA_LUZ)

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

    final = bpy.data.materials.new("Ascua")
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
    p34 = Vector((1.18, 1.74, 1.58))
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
        nombre = "ascua-juego.glb" if DISENO == "base" else "ascua-%s-juego.glb" % DISENO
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
