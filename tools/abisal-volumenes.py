"""Abisal-12: NPC mixto, un bicho de quitina metido en una coraza (cabeza con dos garras y dientes a proa,
anillo blindado con cinco modulos y dos aletas, cuello de tendones con cuatro mangueras, vaina de popa
con dos toberas), construido por codigo.

Uso:
    blender --background --factory-startup --python tools/abisal-volumenes.py -- <carpeta de salida>

    SIN_TEXTURA=1   solo la forma: materiales planos y renders (rapido, para afinar la silueta)

Deja en la carpeta: abisal-12-juego.glb (el asset del cliente), texturas/, renders/, reporte.txt.

Ejes (contrato de normalize-model.py): cabeza hacia +Y, alto en Z, simetria en X. Unidad = medio largo
(de la punta de las garras, y = +1, a las toberas, y = -1). Las medidas salen de concepto/geometria.webp.

Es un cuerpo de revolucion alrededor del eje Y, asi que casi todo sale de tres primitivas:
    torno()    un perfil (y, radio) girado alrededor de Y: anillo, vaina, toberas, cuello, cabeza, ojos
    barrido()  una seccion redonda llevada por una curva: mangueras, garras, dientes
    caja()     rectangulos apilados sobre una base orientada: modulos, luces
"""
import bpy
import bmesh
import os
import sys
from math import cos, pi, radians, sin
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"

# ----------------------------------------------------------------- diales de forma
LADOS = 16                          # lados del anillo y de la vaina (una cara plana mira arriba)
# perfiles (y, radio). Dos puntos con la misma y = un escalon.
ANILLO = [(0.040, 0.260), (0.070, 0.345), (0.070, 0.372), (0.130, 0.372), (0.130, 0.352), (0.430, 0.352),
          (0.430, 0.380), (0.520, 0.380), (0.520, 0.315), (0.400, 0.295)]   # acaba en la boca, hacia dentro
VAINA = [(-0.330, 0.200), (-0.360, 0.290), (-0.420, 0.335), (-0.470, 0.350), (-0.470, 0.376), (-0.600, 0.376),
         (-0.600, 0.352), (-0.680, 0.335), (-0.760, 0.290), (-0.820, 0.230), (-0.855, 0.160)]
CABEZA = [(0.380, 0.290), (0.570, 0.285), (0.570, 0.262), (0.680, 0.252), (0.680, 0.226), (0.770, 0.212),
          (0.770, 0.184), (0.850, 0.160), (0.850, 0.132), (0.905, 0.105), (0.930, 0.050)]       # placas que se montan una sobre otra
CABEZA_LADOS = 12
CABEZA_APLASTA = 0.92               # alto / ancho de la cabeza
CABEZA_Z = 0.000
CUELLO = [(0.060, 0.210), (-0.050, 0.150), (-0.170, 0.125), (-0.290, 0.150), (-0.370, 0.210)]
CUELLO_LADOS = 10
CUELLO_ESTRELLA = 0.16              # cuanto entran y salen las fibras (seccion en estrella)
CUELLO_TORSION = 1.7                # radianes que giran las fibras de un extremo a otro
TOBERA = [(-0.800, 0.085), (-0.900, 0.095), (-0.930, 0.088), (-1.000, 0.088), (-1.000, 0.066), (-0.960, 0.060)]
TOBERA_X = 0.135
TOBERA_LADOS = 10
FUEGO = [(-0.940, 0.058), (-0.975, 0.058)]      # el tapon de luz dentro de cada tobera
OJO = (0.215, 0.640, 0.060, 0.050)  # x, y, z, radio
# modulos sobre el anillo: (angulo desde arriba en grados, y del centro)
MODULOS = [(0.0, 0.245), (32.0, 0.190), (-32.0, 0.190), (63.0, 0.265), (-63.0, 0.265)]
MODULO = [(0.075, 0.130, 0.335), (0.075, 0.130, 0.398), (0.055, 0.104, 0.424)]   # medio ancho, medio largo, radio
MODULO_LUZ = [(0.030, 0.060, 0.418), (0.030, 0.060, 0.432)]
VAINA_LUCES = [(0.0, -0.535), (45.0, -0.535), (-45.0, -0.535)]
VAINA_LUZ = [(0.022, 0.045, 0.370), (0.022, 0.045, 0.384)]
# aleta: secciones (x, y del borde de ataque, y del de salida, z, medio grosor)
ALETA = [(0.300, 0.400, 0.130, -0.020, 0.045), (0.420, 0.320, 0.140, -0.030, 0.030), (0.530, 0.220, 0.150, -0.040, 0.012)]
ALETA_BISEL = 0.030
ALETA_LUZ = (0.445, 0.235, 0.040, 0.014, -0.020, 0.003)     # x, y, medio ancho, medio largo, z de abajo, z de arriba
# mangueras: angulos (grados, 90 = arriba) y recorrido (y, radio al eje, radio del tubo)
MANGUERAS = (40.0, 140.0, 220.0, 320.0)
MANGUERA = [(0.050, 0.270, 0.040), (0.000, 0.275, 0.040), (-0.060, 0.285, 0.026), (-0.130, 0.250, 0.026),
            (-0.200, 0.200, 0.026), (-0.260, 0.205, 0.026), (-0.310, 0.245, 0.040), (-0.360, 0.250, 0.040)]
# garra: curva de Bezier (lado derecho) y radio de la raiz a la punta
GARRA = [(0.210, 0.550, -0.030), (0.400, 0.680, -0.030), (0.330, 0.950, -0.040), (0.150, 1.000, -0.070)]
GARRA_RADIO = (0.070, 0.007)
GARRA_TRAMOS = 7
# dientes: x de la raiz (lado derecho); salen de debajo del morro y se abren en abanico
DIENTES = (0.030, 0.085, 0.135)
DIENTE = (0.870, 0.995, -0.070, -0.110, 0.017, 0.003)   # y raiz, y punta, z raiz, z punta, radio raiz, radio punta
# antena: una manguera fina de cada lado de la cabeza al borde del anillo (Bezier, lado derecho)
ANTENA = [(0.215, 0.620, 0.090), (0.440, 0.760, 0.110), (0.470, 0.580, 0.130), (0.330, 0.460, 0.200)]
ANTENA_RADIO = 0.013                # menos de ~0.012 no llega al juego
ANTENA_TRAMOS = 5
# almenas: bloques sobre la banda de proa del anillo y sobre la de la vaina, uno cada dos caras
ALMENAS_N = 8
ALMENA_ANILLO = (0.475, 0.0, [(0.060, 0.040, 0.375), (0.060, 0.040, 0.400), (0.050, 0.030, 0.408)])   # y, giro, niveles
ALMENA_VAINA = (-0.535, 22.5, [(0.060, 0.055, 0.370), (0.060, 0.055, 0.392), (0.050, 0.045, 0.398)])
DIENTE_ABRE = 1.55                  # la punta queda a x * esto

(M_BLINDAJE, M_MODULO, M_ALA, M_QUITINA, M_GARRA, M_DIENTE, M_OJO, M_TENDON, M_MANGUERA, M_TOBERA,
 M_LUZ, M_FUEGO) = range(12)


# ----------------------------------------------------------------- primitivas
def loft(bm, C, mat, anillos):
    """anillos: listas de (punto, fu, fv[, borde]) con el mismo numero de esquinas. Cierra los dos extremos."""
    filas = []
    for anillo in anillos:
        fila = []
        for dato in anillo:
            vt = bm.verts.new(dato[0])
            vt[C["fu"]], vt[C["fv"]] = dato[1], dato[2]
            vt[C["borde"]], vt[C["tono"]] = (dato[3] if len(dato) > 3 else 0.0), 0.0
            fila.append(vt)
        filas.append(fila)
    n = len(filas[0])
    for j in range(len(filas) - 1):
        for i in range(n):
            i2 = (i + 1) % n
            bm.faces.new((filas[j][i], filas[j][i2], filas[j + 1][i2], filas[j + 1][i])).material_index = mat
    bm.faces.new(filas[0][::-1]).material_index = mat
    bm.faces.new(filas[-1]).material_index = mat


def torno(bm, C, mat, perfil, lados, cx=0.0, cz=0.0, ex=1.0, ez=1.0, torsion=0.0, estrella=0.0):
    """Perfil (y, radio) girado alrededor del eje Y que pasa por (cx, cz). fu = vuelta, fv = avance."""
    n = len(perfil) - 1
    anillos = []
    for j, (y, r) in enumerate(perfil):
        fila = []
        for i in range(lados):
            a = 2 * pi * (i + 0.5) / lados + torsion * j / n
            rr = r * (1.0 + estrella * (1 if i % 2 else -1))
            fila.append((Vector((cx + rr * ex * cos(a), y, cz + rr * ez * sin(a))), i / lados, j / n))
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
        N = (N - T * N.dot(T)).normalized()
        B = T.cross(N)
        anillos.append([(p + (N * cos(2 * pi * i / lados) + B * sin(2 * pi * i / lados)) * radios[j],
                         i / lados, j / (n - 1)) for i in range(lados)])
    loft(bm, C, mat, anillos)


def caja(bm, C, mat, origen, A, B, Nn, niveles):
    """Rectangulos apilados: niveles de (medio lado en A, medio lado en B, altura en Nn).
    fu, fv = posicion en la base (-1..1); borde = 1 del segundo nivel para arriba."""
    o, A, B, Nn = Vector(origen), Vector(A), Vector(B), Vector(Nn)
    a0, b0 = niveles[0][0], niveles[0][1]
    loft(bm, C, mat, [[(o + A * (sa * a) + B * (sb * b) + Nn * h, sa * a / a0, sb * b / b0, 1.0 if k else 0.0)
                       for sa, sb in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
                      for k, (a, b, h) in enumerate(niveles)])


def radial(bm, C, mat, grados, y, niveles):
    """Una caja sentada sobre el cilindro, a `grados` de la vertical."""
    a = radians(90.0 - grados)
    caja(bm, C, mat, (0.0, y, 0.0), (-sin(a), 0.0, cos(a)), (0.0, 1.0, 0.0), (cos(a), 0.0, sin(a)), niveles)


def bezier(p, n):
    p0, p1, p2, p3 = [Vector(q) for q in p]
    return [p0 * (1 - t) ** 3 + p1 * 3 * t * (1 - t) ** 2 + p2 * 3 * t * t * (1 - t) + p3 * t ** 3
            for t in [k / n for k in range(n + 1)]]


def construir():
    bm = bmesh.new()
    # atributos para la pintura (se borran antes de exportar)
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv", "borde", "tono")}
    torno(bm, C, M_BLINDAJE, ANILLO, LADOS)
    torno(bm, C, M_BLINDAJE, VAINA, LADOS)
    torno(bm, C, M_QUITINA, CABEZA, CABEZA_LADOS, cz=CABEZA_Z, ez=CABEZA_APLASTA)
    torno(bm, C, M_TENDON, CUELLO, CUELLO_LADOS, torsion=CUELLO_TORSION, estrella=CUELLO_ESTRELLA)
    for grados, y in MODULOS:
        radial(bm, C, M_MODULO, grados, y, MODULO)
        radial(bm, C, M_LUZ, grados, y, MODULO_LUZ)
    for y, giro, niveles in (ALMENA_ANILLO, ALMENA_VAINA):
        for k in range(ALMENAS_N):
            radial(bm, C, M_MODULO, giro + 360.0 * k / ALMENAS_N, y, niveles)
    for grados, y in VAINA_LUCES:
        radial(bm, C, M_LUZ, grados, y, VAINA_LUZ)
    for g in MANGUERAS:
        a = radians(g)
        barrido(bm, C, M_MANGUERA, [(r * cos(a), y, r * sin(a)) for y, r, _ in MANGUERA],
                [t for _, _, t in MANGUERA], 6, arriba=(cos(a), 0.0, sin(a)))
    for sx in (1, -1):
        torno(bm, C, M_TOBERA, TOBERA, TOBERA_LADOS, cx=sx * TOBERA_X)
        torno(bm, C, M_FUEGO, FUEGO, TOBERA_LADOS, cx=sx * TOBERA_X)
        ox, oy, oz, r = OJO
        torno(bm, C, M_OJO, [(oy - 0.9 * r, 0.45 * r), (oy - 0.4 * r, 0.92 * r), (oy + 0.4 * r, 0.92 * r),
                             (oy + 0.9 * r, 0.45 * r)], 8, cx=sx * ox, cz=oz)
        # aleta: secciones de seis puntos (los dos bordes en bisel). fu = envergadura, fv = cuerda
        secciones = []
        for k, (x, ya, ys, z, g) in enumerate(ALETA):
            b = ALETA_BISEL * g / ALETA[0][4]
            fu = k / (len(ALETA) - 1)
            secciones.append([(Vector((sx * x, yy, z + dz)), fu, fv) for yy, dz, fv in (
                (ya, 0.0, 0.0), (ya - b, g, 0.12), (ys + b * 0.7, g, 0.90), (ys, 0.0, 1.0),
                (ys + b * 0.7, -g, 0.90), (ya - b, -g, 0.12))])
        loft(bm, C, M_ALA, secciones)
        lx, ly, la, lb, z0, z1 = ALETA_LUZ
        caja(bm, C, M_LUZ, (sx * lx, ly, 0.0), (1, 0, 0), (0, 1, 0), (0, 0, 1), [(la, lb, z0), (la, lb, z1)])
        curva = bezier([(sx * x, y, z) for x, y, z in GARRA], GARRA_TRAMOS)
        r0, r1 = GARRA_RADIO
        barrido(bm, C, M_GARRA, curva, [r0 + (r1 - r0) * (k / GARRA_TRAMOS) ** 0.8 for k in range(GARRA_TRAMOS + 1)], 6)
        barrido(bm, C, M_MANGUERA, bezier([(sx * x, y, z) for x, y, z in ANTENA], ANTENA_TRAMOS),
                [ANTENA_RADIO] * (ANTENA_TRAMOS + 1), 4)
        y0, y1, z0, z1, r0, r1 = DIENTE
        for x in DIENTES:
            p0, p1 = Vector((sx * x, y0, z0)), Vector((sx * x * DIENTE_ABRE, y1, z1))
            barrido(bm, C, M_DIENTE, [p0, p0.lerp(p1, 0.5), p1], [r0, (r0 + r1) * 0.55, r1], 4)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("Abisal")
    bm.to_mesh(me)
    bm.free()
    for nombre, color, metal, rugoso in (("Blindaje", (0.07, 0.17, 0.12), 0.2, 0.60),
                                         ("Modulo", (0.09, 0.20, 0.14), 0.2, 0.60),
                                         ("Ala", (0.08, 0.18, 0.13), 0.2, 0.60),
                                         ("Quitina", (0.02, 0.05, 0.14), 0.2, 0.30),
                                         ("Garra", (0.02, 0.05, 0.14), 0.2, 0.30),
                                         ("Diente", (0.30, 0.30, 0.28), 0.5, 0.40),
                                         ("Ojo", (0.50, 0.02, 0.02), 0.0, 0.25),
                                         ("Tendon", (0.012, 0.025, 0.06), 0.1, 0.25),
                                         ("Manguera", (0.22, 0.22, 0.21), 0.8, 0.40),
                                         ("Tobera", (0.04, 0.045, 0.05), 0.7, 0.45),
                                         ("Luz", (0.0, 0.85, 1.0), 0.0, 0.30),
                                         ("Fuego", (0.0, 0.85, 1.0), 0.0, 0.30)):
        m = bpy.data.materials.new(nombre)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rugoso
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=radians(40.0))
    ob = bpy.data.objects.new("Abisal", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------- texturas
# Los colores se calibran en el BESTIARIO: el sol del juego es calido y le suma rojo a todo.
TEX_LADO = 1024
TEX_MUESTRAS = 8
TEX_MARGEN = 3
TEX_ISLA = 0.004
RELIEVE = 0.006

PATINA_SOMBRA = (0.020, 0.065, 0.045)   # el blindaje: verde patina
PATINA = (0.070, 0.170, 0.120)
CANTO_SOMBRA = (0.024, 0.030, 0.024)    # los escalones y el roce: metal tostado
CANTO = (0.066, 0.074, 0.058)
OXIDO = (0.060, 0.025, 0.010)
QUITINA_SOMBRA = (0.006, 0.014, 0.045)  # el bicho: azul abisal
QUITINA = (0.022, 0.055, 0.160)
QUITINA_FILO = (0.090, 0.150, 0.260)    # el filo de cada placa y la punta de las garras
TENDON_SOMBRA = (0.004, 0.008, 0.022)
TENDON = (0.016, 0.032, 0.085)
ACERO_SOMBRA = (0.030, 0.038, 0.046)    # mangueras
ACERO = (0.120, 0.150, 0.170)
HIERRO = (0.020, 0.024, 0.030)          # toberas
HUESO = (0.260, 0.260, 0.235)           # dientes
LUZ = (0.00, 0.80, 1.00)                # lo que emite: ventanas, rendijas y toberas
OJO_COLOR = (0.45, 0.012, 0.012)
OJO_LUZ = (0.55, 0.010, 0.010)
LOSAS_Y = 14.0              # losas por unidad a lo largo
LOSAS_VUELTA = 28.0         # losas en una vuelta entera
JUNTA = 0.16                # grosor de la junta, en fraccion de losa (0.16 / 14 = 0.011 u; menos no llega al juego)
JUNTA_TONO = 0.40           # cuanto queda del color en la junta
LOSA_TONO = 0.55            # cuanto varia el tono de una losa a otra (0 = todas iguales)
ALMENAS = 10.0              # placas en que se parte cada banda saliente
ALMENA_HUECO = 0.14
BANDA_RADIO = 0.362         # a partir de este radio es banda saliente
ROCE = 0.70                 # umbral del ruido: menos = mas metal rozado
OXIDO_UMBRAL = 0.74
MALLA = 26.0                # anillos de la malla trenzada a lo largo de cada manguera
VENTANA = 4.0               # segmentos de cada ventana de luz
VENTANA_HUECO = 0.18
REMACHES = 16.0             # remaches en una vuelta de cada banda
REMACHE_RADIO = 0.014       # en unidades del modelo (menos de ~0.012 no llega al juego)
REMACHE_Y = (0.100, -0.585) # a que altura de y va cada hilera (banda de popa del anillo y canto de la vaina)
REMACHE_COLOR = (0.150, 0.160, 0.140)
RENDIJAS = 8.0              # rendijas de luz alrededor de cada tobera
RENDIJA_Y = (-0.990, -0.942)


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

    def no(f):
        return mate("SUBTRACT", 1.0, f)

    def azar(a, b):
        """Un valor 0..1 fijo por celda (a, b enteros)."""
        v = N.new("ShaderNodeCombineXYZ")
        pon(v.inputs[0], a)
        pon(v.inputs[1], b)
        n = N.new("ShaderNodeTexWhiteNoise")
        n.noise_dimensions = "3D"
        L.new(v.outputs[0], n.inputs["Vector"])
        return n.outputs["Value"]

    u, v, borde = atributo("fu"), atributo("fv"), atributo("borde")
    geo = N.new("ShaderNodeNewGeometry")
    pos, normal = geo.outputs["Position"], geo.outputs["True Normal"]
    xyz = N.new("ShaderNodeSeparateXYZ")
    L.new(pos, xyz.inputs[0])
    x, y, z = xyz.outputs
    nxyz = N.new("ShaderNodeSeparateXYZ")
    L.new(normal, nxyz.inputs[0])
    nx, ny, nz = nxyz.outputs
    negro = (0.0, 0.0, 0.0)
    emite, metal, rug, altura = negro, 0.15, 0.62, 0.0
    mugre = rampa(ruido(pos, 7.0, 4.0), 0.30, 0.80)
    grano = ruido(pos, 70.0, 2.0)
    roce = mate("GREATER_THAN", ruido(pos, 24.0, 3.0), ROCE)
    oxido = mate("GREATER_THAN", ruido(pos, 16.0, 4.0), OXIDO_UMBRAL)
    canto = mezcla(mate("MULTIPLY", mugre, mate("MULTIPLY_ADD", grano, 0.5, 0.5)), CANTO_SOMBRA, CANTO)
    escalon = mate("GREATER_THAN", mate("ABSOLUTE", ny), 0.9)      # cara que mira a proa o a popa

    def patina(fila, col):
        """Verde de losas: tono propio por losa, junta oscura alrededor."""
        tono = mate("MULTIPLY_ADD", azar(mate("FLOOR", col), mate("FLOOR", fila)), LOSA_TONO,
                    mate("MULTIPLY", mugre, 1.0 - LOSA_TONO))
        junta = o_(mate("LESS_THAN", mate("FRACT", fila), JUNTA), mate("LESS_THAN", mate("FRACT", col), JUNTA))
        return mezcla(tono, PATINA_SOMBRA, PATINA), junta

    if mat.name == "Blindaje":
        ang = mate("ARCTAN2", z, x)
        fila = mate("MULTIPLY", y, LOSAS_Y)
        col = mate("ADD", mate("MULTIPLY", ang, LOSAS_VUELTA / (2 * pi)), mate("MULTIPLY", mate("FLOOR", fila), 0.5))
        verde, junta = patina(fila, col)
        radio = mate("SQRT", mate("ADD", mate("MULTIPLY", x, x), mate("MULTIPLY", z, z)))
        banda = y_(mate("GREATER_THAN", radio, BANDA_RADIO), no(escalon))
        hueco = y_(banda, mate("LESS_THAN", mate("FRACT", mate("MULTIPLY", ang, ALMENAS / (2 * pi))), ALMENA_HUECO))
        junta = o_(y_(junta, no(escalon)), hueco)
        # remaches: puntos de metal en hilera sobre las bandas
        da = mate("MULTIPLY", mate("SUBTRACT", mate("FRACT", mate("MULTIPLY", ang, REMACHES / (2 * pi))), 0.5),
                  2 * pi * 0.375 / REMACHES)
        remache = 0.0
        for yc in REMACHE_Y:
            dy = mate("SUBTRACT", y, yc)
            d2 = mate("ADD", mate("MULTIPLY", da, da), mate("MULTIPLY", dy, dy))
            remache = mate("MAXIMUM", remache, mate("LESS_THAN", d2, REMACHE_RADIO ** 2))
        remache = y_(remache, banda)
        junta = y_(junta, no(remache))
        metalico = y_(o_(escalon, roce), no(junta))
        base = mezcla(metalico, verde, canto)
        base = mezcla(y_(oxido, no(junta)), base, OXIDO)
        base = mezcla(junta, base, [c * JUNTA_TONO for c in PATINA_SOMBRA])
        base = mezcla(remache, base, REMACHE_COLOR)
        metal = mate("MAXIMUM", mate("MULTIPLY_ADD", metalico, 0.35, 0.15), mate("MULTIPLY", remache, 0.7))
        altura = mate("ADD", mate("SUBTRACT", mate("MULTIPLY", grano, 0.2), junta), remache)
    elif mat.name in ("Modulo", "Ala"):
        if mat.name == "Modulo":
            m = mate("MAXIMUM", mate("ABSOLUTE", u), mate("ABSOLUTE", v))
            tope = MODULO[-1][0] / MODULO[0][0]
            bisel = y_(mate("GREATER_THAN", borde, 0.99), mate("GREATER_THAN", m, tope + 0.03))
            verde, junta = patina(mate("MULTIPLY", v, 1.5), mate("MULTIPLY", u, 1.0))
            junta = y_(junta, mate("LESS_THAN", m, tope))
        else:
            bisel = o_(mate("LESS_THAN", v, 0.115), mate("GREATER_THAN", v, 0.905))
            verde, junta = patina(mate("MULTIPLY", y, LOSAS_Y), mate("MULTIPLY", x, LOSAS_Y))
            junta = y_(junta, no(bisel))
        metalico = y_(o_(bisel, roce), no(junta))
        base = mezcla(metalico, verde, canto)
        base = mezcla(y_(oxido, no(junta)), base, OXIDO)
        base = mezcla(junta, base, [c * JUNTA_TONO for c in PATINA_SOMBRA])
        metal = mate("MULTIPLY_ADD", metalico, 0.35, 0.15)
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, 0.2), junta)
    elif mat.name in ("Quitina", "Garra"):
        pecas = mate("GREATER_THAN", ruido(pos, 55.0, 2.0), 0.66)
        base = mezcla(mugre, QUITINA_SOMBRA, QUITINA)
        base = mezcla(mate("MULTIPLY", pecas, 0.35), base, QUITINA_FILO)
        filo = escalon if mat.name == "Quitina" else rampa(v, 0.62, 0.95)
        base = mezcla(filo, base, QUITINA_FILO)
        metal, rug = 0.25, 0.28
        altura = mate("MULTIPLY", ruido(pos, 34.0, 3.0), 0.6)
    elif mat.name == "Diente":
        base = mezcla(mugre, [c * 0.5 for c in HUESO], HUESO)
        metal, rug = 0.5, 0.35
    elif mat.name == "Ojo":
        base = OJO_COLOR
        emite = OJO_LUZ
        rug = 0.2
    elif mat.name == "Tendon":
        hebra = ruido(pos, 22.0, 2.0)
        base = mezcla(mate("MULTIPLY", mugre, hebra), TENDON_SOMBRA, TENDON)
        metal, rug = 0.2, 0.25
        altura = hebra
    elif mat.name == "Manguera":
        aro = mate("LESS_THAN", mate("FRACT", mate("MULTIPLY", v, MALLA)), 0.5)
        racor = o_(mate("LESS_THAN", v, 0.16), mate("GREATER_THAN", v, 0.84))    # en la antena, sus dos extremos
        base = mezcla(mate("MULTIPLY", aro, no(racor)), ACERO, ACERO_SOMBRA)
        metal, rug = 0.8, 0.4
        altura = aro
    elif mat.name == "Tobera":
        ang = mate("ARCTAN2", z, mate("SUBTRACT", mate("ABSOLUTE", x), TOBERA_X))
        rendija = y_(entre(y, RENDIJA_Y[0], RENDIJA_Y[1]), no(escalon),
                     mate("LESS_THAN", mate("FRACT", mate("MULTIPLY", ang, RENDIJAS / (2 * pi))), 0.55))
        base = mezcla(mate("MULTIPLY_ADD", grano, 0.5, 0.25), HIERRO, [c * 2.2 for c in HIERRO])
        base = mezcla(rendija, base, negro)
        emite = mezcla(rendija, negro, LUZ)
        metal, rug = 0.7, 0.45
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, 0.2), rendija)
    elif mat.name == "Luz":
        # ventana partida en segmentos a lo largo (fv va de -1 a 1)
        hueco = mate("LESS_THAN", mate("FRACT", mate("MULTIPLY_ADD", v, VENTANA * 0.5, VENTANA * 0.5 + VENTANA_HUECO * 0.5)),
                     VENTANA_HUECO)
        base = (0.0, 0.025, 0.035)
        emite = mezcla(hueco, LUZ, negro)
        rug = 0.3
    else:   # Fuego: el tapon de cada tobera
        base = (0.0, 0.025, 0.035)
        emite = LUZ
        rug = 0.3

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

    final = bpy.data.materials.new("Abisal")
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
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "abisal-12-juego.glb"),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=92)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
