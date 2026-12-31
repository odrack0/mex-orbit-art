"""Nimbo-03: NAVE (la primera y la mas basica), modelada por codigo. Un huevo: casco bajo (panza negra
acanalada, paneles rojos, banda de aluminio que envuelve la proa y sube hacia popa), cupula de cristal
oscuro encima, cono de proa, propulsor unico a popa y dos aletas.

  blender --background --factory-startup --python tools/nimbo-volumenes.py -- source/3d-models/procedural/nimbo-03
  SIN_TEXTURA=1 ...   # solo la forma, renders en renders-forma/

Ejes: proa hacia +Y, alto en Z. Unidad ~ la eslora. Al ser nave lleva MARCADORES (nodos vacios) para el
cliente: tobera_1 (boca del propulsor, su escala = el ancho de la boca) y canon_izq / canon_der.
Diales documentados en el README de arte.
"""
import bpy
import bmesh
import os
import sys
from math import cos, pi, radians, sin
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"

# ----------------------------------------------------------------- diales de forma
# el casco bajo, de proa a popa: (y, medio ancho, z de la panza, z de la linea de cintura)
CASCO = [(0.420, 0.130, -0.160, 0.000), (0.360, 0.195, -0.195, 0.022), (0.240, 0.255, -0.217, 0.042),
         (0.050, 0.292, -0.226, 0.052), (-0.150, 0.300, -0.226, 0.060), (-0.320, 0.280, -0.212, 0.060),
         (-0.400, 0.225, -0.175, 0.052)]
CASCO_ANILLOS = 12
CASCO_LADOS = 24
CASCO_CUADRA = 0.80         # exponente de la seccion: 1 = elipse, menos = mas cuadrada
CASCO_TECHO = 0.030         # cuanto abomba la tapa de arriba (queda bajo la cupula)
# la cupula: (y, medio ancho, z de la base, alto)
CUPULA = [(0.335, 0.050, 0.008, 0.025), (0.270, 0.150, 0.020, 0.100), (0.130, 0.232, 0.036, 0.185),
          (-0.050, 0.265, 0.046, 0.240), (-0.230, 0.262, 0.052, 0.238), (-0.370, 0.222, 0.058, 0.195),
          (-0.455, 0.135, 0.085, 0.105)]
CUPULA_ANILLOS = 11
CUPULA_LADOS = 20
CUPULA_CUADRA = 0.88
# la proa: aro oscuro y cono, tornos sobre el eje +Y. Perfil (radio, avance)
PROA = (0.420, -0.070)      # y, z del centro
PROA_ARO = [(0.118, -0.020), (0.118, 0.022), (0.092, 0.034), (0.092, 0.052), (0.066, 0.058)]
PROA_CONO = [(0.062, 0.050), (0.058, 0.070), (0.004, 0.170)]
# el propulsor: tornos sobre el eje -Y
POPA = (-0.395, -0.062)
POPA_COLLAR = [(0.160, -0.020), (0.160, 0.040), (0.146, 0.050)]
POPA_ARO = [(0.140, 0.040), (0.140, 0.125), (0.122, 0.125)]
POPA_DENTRO = [(0.122, 0.125), (0.085, 0.045), (0.030, 0.035), (0.004, 0.060)]
TORNO_LADOS = 20
# la turbina: alabes dentro del propulsor
ALABES = 10
ALABE = (0.032, 0.112, 0.086)       # radio de dentro, radio de fuera y a que fondo van (avance desde POPA)
ALABE_CUERDA = (0.022, 0.004)       # media cuerda y medio grueso
ALABE_GIRO = 35.0                   # cuanto se tuerce el alabe respecto al plano del disco, en grados
# las aletas: raiz y punta, cada una (x, y de delante, y de detras, z de arriba, z de abajo)
ALETA = ((0.262, -0.090, -0.350, -0.105, -0.150), (0.368, -0.375, -0.455, -0.128, -0.146))
# marcadores para el cliente
TOBERA_Y = POPA[0] - 0.125  # el filo de salida
TOBERA_ANCHO = 0.244
CANON = (0.150, 0.400, -0.070)

M_CASCO, M_CRISTAL, M_ACERO, M_OSCURO, M_TOBERA, M_ALABE = range(6)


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


def loft(bm, C, mat, anillos, tapas=(True, True)):
    """anillos: listas de (punto, fu, fv) con el mismo numero de esquinas. tapas = si cierra el primer
    extremo y el ultimo (la boca del propulsor va abierta: con tapa era un disco plano que tapaba la turbina)."""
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


def torno(bm, C, mat, centro, sentido, perfil, lados, tapas=(True, True)):
    """perfil (radio, avance) girado alrededor del eje Y; sentido = +1 hacia proa, -1 hacia popa.
    fu = vuelta (0..1), fv = avance por el perfil (0..1)."""
    n = len(perfil) - 1
    loft(bm, C, mat, [[(Vector((r * cos(2 * pi * i / lados), centro[0] + sentido * d, centro[1] + r * sin(2 * pi * i / lados))),
                        i / lados, j / n) for i in range(lados)] for j, (r, d) in enumerate(perfil)], tapas)


def construir():
    bm = bmesh.new()
    # atributos para la pintura (se borran antes de exportar). En el casco: fu = altura dentro de la seccion
    # (0 = panza, 1 = cintura), fv = eslora (0 = popa, 1 = proa).
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv")}
    y0, y1 = CASCO[0][0], CASCO[-1][0]
    anillos = []
    for k in range(CASCO_ANILLOS):
        y = y0 + (y1 - y0) * k / (CASCO_ANILLOS - 1)
        w, zb, zt = curva(CASCO, y)
        anillo = []
        for i in range(CASCO_LADOS):
            a = 2 * pi * i / CASCO_LADOS
            s = sin(a)
            x = w * potencia(cos(a), CASCO_CUADRA)
            z = zt + (CASCO_TECHO * s if s >= 0 else (zt - zb) * potencia(s, CASCO_CUADRA))
            anillo.append((Vector((x, y, z)), min(1.0, (z - zb) / (zt - zb)), (y - y1) / (y0 - y1)))
        anillos.append(anillo)
    loft(bm, C, M_CASCO, anillos)
    y0, y1 = CUPULA[0][0], CUPULA[-1][0]
    anillos = []
    for k in range(CUPULA_ANILLOS):
        y = y0 + (y1 - y0) * k / (CUPULA_ANILLOS - 1)
        w, zb, alto = curva(CUPULA, y)
        anillo = []
        for i in range(CUPULA_LADOS):
            a = 2 * pi * i / CUPULA_LADOS
            s = sin(a)
            anillo.append((Vector((w * potencia(cos(a), CUPULA_CUADRA), y,
                                   zb + (alto * potencia(s, CUPULA_CUADRA) if s >= 0 else 0.02 * s))),
                           i / CUPULA_LADOS, k / (CUPULA_ANILLOS - 1)))
        anillos.append(anillo)
    loft(bm, C, M_CRISTAL, anillos)
    torno(bm, C, M_OSCURO, PROA, 1, PROA_ARO, TORNO_LADOS)
    torno(bm, C, M_ACERO, PROA, 1, PROA_CONO, TORNO_LADOS)
    torno(bm, C, M_OSCURO, POPA, -1, POPA_COLLAR, TORNO_LADOS)
    torno(bm, C, M_ACERO, POPA, -1, POPA_ARO, TORNO_LADOS, (True, False))
    torno(bm, C, M_TOBERA, POPA, -1, POPA_DENTRO, TORNO_LADOS, (False, True))
    g = radians(ALABE_GIRO)
    for k in range(ALABES):
        a = 2 * pi * k / ALABES
        radial, tangente, eje = Vector((cos(a), 0.0, sin(a))), Vector((-sin(a), 0.0, cos(a))), Vector((0.0, -1.0, 0.0))
        cuerda = (cos(g) * tangente + sin(g) * eje) * ALABE_CUERDA[0]
        grueso = (-sin(g) * tangente + cos(g) * eje) * ALABE_CUERDA[1]
        centro = Vector((0.0, POPA[0] - ALABE[2], POPA[1]))
        loft(bm, C, M_ALABE, [[(centro + radial * r + sc * cuerda + sg * grueso, 0.0, 0.0)
                               for sc, sg in ((1, 1), (-1, 1), (-1, -1), (1, -1))] for r in ALABE[:2]])
    for lado in (1, -1):
        loft(bm, C, M_OSCURO, [[(Vector((lado * x, ya, za)), u, 0.0), (Vector((lado * x, yb, za)), u, 1.0),
                                (Vector((lado * x, yb, zb)), u, 1.0), (Vector((lado * x, ya, zb)), u, 0.0)]
                               for u, (x, ya, yb, za, zb) in enumerate(ALETA)])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("Nimbo")
    bm.to_mesh(me)
    bm.free()
    for nombre, color, metal, rugoso in (("Casco", (0.45, 0.02, 0.02), 0.4, 0.30),
                                         ("Cristal", (0.02, 0.02, 0.025), 0.0, 0.12),
                                         ("Acero", (0.45, 0.47, 0.50), 0.7, 0.35),
                                         ("Oscuro", (0.05, 0.05, 0.055), 0.4, 0.50),
                                         ("Tobera", (0.03, 0.03, 0.03), 0.5, 0.50),
                                         ("Alabe", (0.02, 0.02, 0.02), 0.3, 0.50)):
        m = bpy.data.materials.new(nombre)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rugoso
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=radians(42.0))
    ob = bpy.data.objects.new("Nimbo", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------- texturas
# Los colores se calibran con la luz del JUEGO: el ambiente es calido y le suma rojo a todo.
TEX_LADO = 1024
TEX_MUESTRAS = 8
TEX_MARGEN = 3
TEX_ISLA = 0.004
RELIEVE = 0.006

ROJO_SOMBRA = (0.200, 0.004, 0.008)     # la pintura
ROJO = (0.480, 0.012, 0.018)
ALUMINIO_SOMBRA = (0.210, 0.350, 0.420) # la banda (con poco rojo: el ambiente lo anade)
ALUMINIO = (0.380, 0.600, 0.700)
PANZA = (0.012, 0.012, 0.014)           # la panza acanalada
PANZA_CLARA = (0.045, 0.045, 0.050)
CRISTAL = (0.010, 0.010, 0.014)
CRISTAL_BRILLO = (0.070, 0.080, 0.100)  # el reflejo pintado del cristal
MARCO = (0.050, 0.050, 0.056)           # el nervio y el aro de la cupula
ASIENTO = (0.085, 0.032, 0.014)
ACERO_SOMBRA = (0.120, 0.160, 0.185)
ACERO = (0.270, 0.420, 0.490)
OSCURO_SOMBRA = (0.018, 0.018, 0.020)
OSCURO = (0.060, 0.060, 0.066)
AMBAR = (1.000, 0.200, 0.000)           # lo que emite (con mas verde, en el juego sale amarillo)
PANZA_HASTA = 0.27          # hasta que altura (fu) llega la panza negra
COSTILLAS = 30.0            # costillas de la panza por unidad de eslora
ALU_RAMPA = (0.38, 0.93)    # de donde a donde (fv) baja la linea del aluminio hacia la proa
ALU_LINEA = (1.06, 0.60)    # altura (fu) de esa linea a popa y en la proa (mas de 1 = a popa no hay aluminio)
BRAZO = (0.80, 0.045, 0.170, 0.14)   # los brazos de la mascara de proa: desde donde (fv), medio ancho abajo (|x|), cuanto abre con la altura, y desde que altura (fu)
REJILLA = (0.60, 0.685, 0.05, 0.17, 36.0)   # rendijas del aluminio: fv de..a, cuanto por encima de la linea (fu) de..a, y cuantas por unidad de fv
REJILLA_NERVIO = (0.090, 0.170, 70.0, 0.014)    # rendijas del nervio de la cupula: y de..a, cuantas por unidad, medio ancho
JUNTA = 0.012               # medio grosor de la junta entre aluminio y rojo (en fu)
PANEL = (0.30, 0.006)       # la junta vertical del panel rojo: donde (fv) y medio grosor
LUZ_COSTADO = (0.035, 0.085, 0.56, 0.74)    # la tira ambar bajo el aluminio: de donde a donde bajo la linea (fu) y a lo largo (fv)
BRANQUIAS = (0.33, 0.43, 0.36, 0.50, 36.0)  # rendijas del panel: fv de..a, fu de..a, y cuantas por unidad de fu
NERVIO = 0.024              # medio ancho del nervio central de la cupula
ARO = (-0.060, 0.55, 0.022) # el aro de la cupula: y donde nace, cuanto se inclina con la altura, medio grosor
ASIENTO_CAJA = (-0.150, 0.040, 0.120, 0.215, 0.090)     # y, medio largo, z de..a, y a partir de que |x|
LUZ_CABINA = (-0.020, 0.060, 0.075, 0.090)              # las luces de dentro: y, medio largo, z de..a
ALETA_LUZ = (0.30, 0.60, 0.42, 0.58)
TOBERA_LUZ = (0.15, 0.85)   # el resplandor del fondo del propulsor: cuanto emite en la boca y en el fondo    # la luz de la aleta: fu de..a (raiz a punta), fv de..a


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

    def cerca(v, centro, medio):
        return mate("LESS_THAN", mate("ABSOLUTE", mate("SUBTRACT", v, centro)), medio)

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

    u, v = atributo("fu"), atributo("fv")
    geo = N.new("ShaderNodeNewGeometry")
    pos, normal = geo.outputs["Position"], geo.outputs["True Normal"]
    pxyz = N.new("ShaderNodeSeparateXYZ")
    L.new(pos, pxyz.inputs[0])
    px, py, pz = pxyz.outputs
    apx = mate("ABSOLUTE", px)
    nxyz = N.new("ShaderNodeSeparateXYZ")
    L.new(normal, nxyz.inputs[0])
    nz = nxyz.outputs[2]
    negro = (0.0, 0.0, 0.0)
    emite, metal, rug, altura = negro, 0.1, 0.5, 0.0
    mugre = rampa(ruido(pos, 6.0, 3.0), 0.25, 0.80)
    grano = ruido(pos, 70.0, 2.0)

    if mat.name == "Casco":
        linea = mate("MULTIPLY_ADD", rampa(v, ALU_RAMPA[0], ALU_RAMPA[1]), ALU_LINEA[1] - ALU_LINEA[0], ALU_LINEA[0])
        bajo = mate("SUBTRACT", linea, u)                   # cuanto queda por debajo de la linea del aluminio
        brazo = y_(mate("GREATER_THAN", v, BRAZO[0]), mate("GREATER_THAN", u, BRAZO[3]),
                   mate("LESS_THAN", apx, mate("MULTIPLY_ADD", u, BRAZO[2], BRAZO[1])))
        alu = o_(mate("LESS_THAN", bajo, 0.0), brazo)
        panza = y_(no(alu), mate("LESS_THAN", u, PANZA_HASTA))
        rojo = y_(no(alu), no(panza))
        costilla = mate("GREATER_THAN", mate("FRACT", mate("MULTIPLY", py, COSTILLAS)), 0.5)
        junta = o_(y_(no(panza), no(brazo), cerca(bajo, 0.0, JUNTA)), y_(rojo, cerca(v, PANEL[0], PANEL[1])),
                   y_(rojo, cerca(u, PANZA_HASTA, JUNTA)))
        rendija = y_(rojo, entre(v, BRANQUIAS[0], BRANQUIAS[1]), entre(u, BRANQUIAS[2], BRANQUIAS[3]),
                     mate("GREATER_THAN", mate("FRACT", mate("MULTIPLY", u, BRANQUIAS[4])), 0.5))
        rendija = o_(rendija, y_(alu, entre(v, REJILLA[0], REJILLA[1]), entre(bajo, -REJILLA[3], -REJILLA[2]),
                                 mate("GREATER_THAN", mate("FRACT", mate("MULTIPLY", v, REJILLA[4])), 0.5)))
        luz = y_(no(alu), entre(bajo, LUZ_COSTADO[0], LUZ_COSTADO[1]), entre(v, LUZ_COSTADO[2], LUZ_COSTADO[3]))
        cepillado = ruido(pos, 160.0, 1.0)
        base = mezcla(mate("MULTIPLY_ADD", mugre, 0.6, 0.4), ROJO_SOMBRA, ROJO)
        base = mezcla(alu, base, mezcla(mate("MULTIPLY_ADD", cepillado, 0.6, 0.4), ALUMINIO_SOMBRA, ALUMINIO))
        base = mezcla(panza, base, mezcla(costilla, PANZA, PANZA_CLARA))
        base = mezcla(o_(junta, rendija), base, PANZA)
        base = mezcla(luz, base, (0.060, 0.016, 0.000))     # donde emite, el color base va apagado
        emite = mezcla(luz, negro, AMBAR)
        metal = mate("MULTIPLY_ADD", alu, -0.20, 0.35)     # el aluminio con poco metal: sin reflejos, en el juego el metal se apaga y sale marron
        rug = mate("MULTIPLY_ADD", panza, 0.35, 0.30)
        altura = mate("SUBTRACT", mate("ADD", mate("MULTIPLY", y_(panza, costilla), 0.8), mate("MULTIPLY", grano, 0.08)),
                      o_(junta, rendija))
    elif mat.name == "Cristal":
        nervio = mate("LESS_THAN", apx, NERVIO)
        aro = cerca(mate("MULTIPLY_ADD", pz, ARO[1], py), ARO[0] + ARO[1] * 0.05, ARO[2])
        marco = o_(nervio, aro)
        rejilla = y_(entre(py, REJILLA_NERVIO[0], REJILLA_NERVIO[1]), mate("LESS_THAN", apx, REJILLA_NERVIO[3]),
                     mate("GREATER_THAN", mate("FRACT", mate("MULTIPLY", py, REJILLA_NERVIO[2])), 0.5))
        asiento = y_(cerca(py, ASIENTO_CAJA[0], ASIENTO_CAJA[1]), entre(pz, ASIENTO_CAJA[2], ASIENTO_CAJA[3]),
                     mate("GREATER_THAN", apx, ASIENTO_CAJA[4]))
        luz = y_(cerca(py, LUZ_CABINA[0], LUZ_CABINA[1]), entre(pz, LUZ_CABINA[2], LUZ_CABINA[3]))
        brillo = y_(rampa(nz, 0.55, 0.95), rampa(ruido(pos, 3.0, 1.0), 0.45, 0.60))
        base = mezcla(mate("MULTIPLY", brillo, 0.8), CRISTAL, CRISTAL_BRILLO)
        base = mezcla(asiento, base, ASIENTO)
        base = mezcla(marco, base, MARCO)
        base = mezcla(rejilla, base, CRISTAL)
        base = mezcla(y_(luz, no(marco)), base, (0.060, 0.016, 0.000))
        emite = mezcla(mate("MULTIPLY", y_(luz, no(marco)), 0.8), negro, AMBAR)
        rug = mate("MULTIPLY_ADD", marco, 0.40, 0.12)
        metal = mate("MULTIPLY", marco, 0.4)
        altura = mate("MULTIPLY", marco, 0.6)
    elif mat.name == "Acero":
        base = mezcla(mate("MULTIPLY", mugre, mate("MULTIPLY_ADD", grano, 0.4, 0.6)), ACERO_SOMBRA, ACERO)
        metal, rug = 0.25, 0.36
        altura = mate("MULTIPLY", grano, 0.15)
    elif mat.name == "Oscuro":
        base = mezcla(mugre, OSCURO_SOMBRA, OSCURO)
        luz = y_(entre(u, ALETA_LUZ[0], ALETA_LUZ[1]), entre(v, ALETA_LUZ[2], ALETA_LUZ[3]),
                 mate("GREATER_THAN", nz, 0.5), mate("GREATER_THAN", apx, 0.25), mate("LESS_THAN", py, 0.0))
        base = mezcla(luz, base, (0.060, 0.016, 0.000))
        emite = mezcla(luz, negro, AMBAR)
        metal, rug = 0.4, 0.5
        altura = mate("MULTIPLY", grano, 0.15)
    elif mat.name == "Alabe":       # la turbina: casi negra, a contraluz del resplandor del fondo
        base = OSCURO_SOMBRA
        metal, rug = 0.3, 0.5
    else:   # Tobera: el interior del propulsor, oscuro, con resplandor hacia el fondo (fv = 0 boca, 1 fondo)
        base = (0.030, 0.009, 0.000)
        emite = mezcla(mate("MULTIPLY_ADD", rampa(v, 0.0, 1.0), TOBERA_LUZ[1] - TOBERA_LUZ[0], TOBERA_LUZ[0]), negro, AMBAR)
        metal, rug = 0.2, 0.5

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

    final = bpy.data.materials.new("Nimbo")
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
    p34 = Vector((1.25, 1.85, 1.55))
    for nombre, cam, (rx, ry) in (
            ("tres-cuartos", camara("C34", p34, c - p34, (0, 0, 1), lente=50.0), (1200, 900)),
            ("superior", camara("CSup", (0, 0, 5), (0, 0, -1), (0, 1, 0), orto=1.5), (800, 800)),
            ("inferior", camara("CInf", (0, 0, -5), (0, 0, 1), (0, 1, 0), orto=1.5), (800, 800)),
            ("lateral", camara("CLat", (5, 0, 0), (-1, 0, 0), (0, 0, 1), orto=1.5), (1000, 600)),
            ("frontal", camara("CFro", (0, 5, 0), (0, -1, 0), (0, 0, 1), orto=1.5), (1000, 600))):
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
        for nombre in ("fu", "fv"):     # si salen como COLOR_0, Godot tine el albedo con ellos
            me.attributes.remove(me.attributes[nombre])
        # el pivote va al centro de la caja (el giro del cliente es sobre el origen); se mueve
        # DESPUES de hornear, y los marcadores con el
        centro = Vector([(max(v.co[i] for v in me.vertices) + min(v.co[i] for v in me.vertices)) / 2
                         for i in range(3)])
        for v in me.vertices:
            v.co -= centro
        marcas = []
        for nombre, p, ancho in (("tobera_1", (0.0, TOBERA_Y, POPA[1]), TOBERA_ANCHO),
                                 ("canon_izq", (-CANON[0], CANON[1], CANON[2]), 0.05),
                                 ("canon_der", (CANON[0], CANON[1], CANON[2]), 0.05)):
            m = bpy.data.objects.new(nombre, None)
            m.location = Vector(p) - centro
            m.scale = (ancho, ancho, ancho)     # el cliente lee el ancho de la boca de la escala del nodo
            bpy.context.scene.collection.objects.link(m)
            marcas.append(m)
        for o in bpy.data.objects:
            o.select_set(o is ob or o in marcas)
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "nimbo-03-juego.glb"),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=92)
        for m in marcas:
            bpy.data.objects.remove(m)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
