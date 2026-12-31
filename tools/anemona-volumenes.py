"""Anemona-14: NPC organico radial. Una cupula de membrana con una roseta de diez petalos alrededor de
la boca, ocho bulbos de luz en tallo alrededor y cuatro tentaculos con cilios que se arquean y acaban
en gancho. Construido por codigo.

Uso:
    blender --background --factory-startup --python tools/anemona-volumenes.py -- <carpeta de salida>

    SIN_TEXTURA=1   solo la forma: materiales planos y renders (rapido, para afinar la silueta)

Deja en la carpeta: anemona-14-juego.glb (el asset del cliente), texturas/, renders/, reporte.txt.

Ejes: alto en Z, simetria en X y en Y. Unidad = del eje de la boca a la punta de los bulbos de los cuatro
puntos cardinales (radio 1). Las medidas salen de concepto/geometria.webp.

Primitivas:
    cuerpo()   anillos horizontales (z, radio): la cupula, con la boca hundida en lo alto
    barrido()  una seccion redonda llevada por una curva: bulbos con su tallo, tentaculos, cilios
La roseta de petalos NO es geometria: se pinta por la posicion (ver _arbol) y sale en relieve.
"""
import bpy
import bmesh
import os
import sys
from math import cos, pi, radians, sin
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"

# ----------------------------------------------------------------- diales de forma
CUPULA = [(-0.170, 0.100), (-0.140, 0.400), (-0.050, 0.540), (0.080, 0.560), (0.220, 0.500), (0.360, 0.360),
          (0.460, 0.200), (0.500, 0.090), (0.470, 0.045), (0.400, 0.030)]   # (z, radio); acaba en la boca
CUPULA_LADOS = 20
# bulbo con su tallo: (distancia al eje, radio de la seccion)
BULBO = [(0.450, 0.070), (0.560, 0.058), (0.640, 0.085), (0.710, 0.140), (0.790, 0.170), (0.880, 0.155),
         (0.945, 0.105), (0.985, 0.040)]
BULBO_LADOS = 8
BULBOS = ((0.0, 1.00), (90.0, 1.00), (180.0, 1.00), (270.0, 1.00),
          (33.0, 0.96), (147.0, 0.96), (213.0, 0.96), (327.0, 0.96))     # (grados, escala del largo)
BULBO_Z = 0.000
# tentaculo del primer cuadrante (los otros tres son su espejo): puntos de paso y grosor de raiz y de punta
TENTACULO = [(0.280, 0.400, 0.100), (0.400, 0.580, 0.200), (0.520, 0.760, 0.300), (0.660, 0.890, 0.330),
             (0.820, 0.930, 0.280), (0.950, 0.880, 0.200), (1.010, 0.780, 0.150), (0.985, 0.700, 0.140),
             (0.930, 0.690, 0.150), (0.915, 0.735, 0.160)]
TENTACULO_GROSOR = (0.055, 0.012)
TENTACULO_LADOS = 5
TENTACULO_SUAVE = 2                 # puntos por tramo al suavizar la curva
CILIOS = (3, 14)                    # entre que puntos de la curva suavizada lleva cilios (el gancho no)
CILIO = (0.075, 0.014, 0.4)         # largo, grosor de la raiz, cuanto apunta hacia arriba

# la roseta en volumen: cada petalo es una media cana cerrada en gota, apoyada sobre la cupula
ROSETA = 10                         # petalos (tiene que coincidir con PETALOS, el de la pintura)
ROSETA_RADIO = (0.120, 0.500)       # de que radio a que radio va cada petalo (en planta)
ROSETA_ANCHO = 0.40                 # medio ancho maximo, en fraccion de su sector
ROSETA_PANZA = 1.4                  # > 1 lleva la panza hacia fuera
ROSETA_GROSOR = 0.030               # radio del cordon
ROSETA_SALE = -0.010                # altura del eje del cordon respecto a la piel (negativo: los bordes se hunden)
ROSETA_PASOS = (0.0, 0.07, 0.17, 0.30, 0.45, 0.60, 0.75, 0.89, 1.0)    # avances muestreados por cada lado de la gota
ROSETA_CARAS = 4                    # caras del arco (media cana): 4 = tan redondo como un tubo de 8 lados
ROSETA_CENTRO_Z = -0.150            # desde que punto del eje "mira hacia fuera" el arco (el centro de la cupula)

M_DOMO, M_BULBO, M_TENTACULO, M_NERVIO = range(4)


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


def cuerpo(bm, C, mat, perfil, lados):
    """Anillos horizontales (z, radio). fu = vuelta, fv = avance por el perfil."""
    n = len(perfil) - 1
    loft(bm, C, mat, [[(Vector((r * cos(2 * pi * i / lados), r * sin(2 * pi * i / lados), z)), i / lados, j / n)
                       for i in range(lados)] for j, (z, r) in enumerate(perfil)])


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


def cordon(bm, C, mat, puntos, radio, caras, centro):
    """Media cana cerrada en lazo: solo el arco de arriba, sin fondo ni tapas (lo de abajo iria enterrado).
    El arco se abre hacia fuera de `centro`. fu = a traves del arco, fv = avance por el lazo."""
    pts = [Vector(p) for p in puntos]
    n = len(pts)
    filas = []
    for j, p in enumerate(pts):
        T = (pts[(j + 1) % n] - pts[j - 1]).normalized()
        Nn = p - centro
        Nn = (Nn - T * Nn.dot(T)).normalized()
        B = T.cross(Nn)
        fila = []
        for i in range(caras + 1):
            a = pi * i / caras
            vt = bm.verts.new(p + (B * cos(a) + Nn * sin(a)) * radio)
            vt[C["fu"]], vt[C["fv"]], vt[C["borde"]], vt[C["tono"]] = i / caras, j / n, 0.0, 0.0
            fila.append(vt)
        filas.append(fila)
    for j in range(n):
        j2 = (j + 1) % n
        for i in range(caras):
            bm.faces.new((filas[j][i], filas[j][i + 1], filas[j2][i + 1], filas[j2][i])).material_index = mat


def suave(puntos, sub):
    """Curva de Catmull-Rom por los puntos de paso, con `sub` muestras por tramo."""
    P = [Vector(p) for p in puntos]
    P = [P[0]] + P + [P[-1]]
    salida = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(sub):
            t = k / sub
            salida.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                 + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    salida.append(P[-2])
    return salida


def altura_cupula(rho):
    """Altura de la piel de la cupula (su mitad de arriba) a un radio dado."""
    arriba = CUPULA[max(range(len(CUPULA)), key=lambda i: CUPULA[i][1]):]
    for (z0, r0), (z1, r1) in zip(arriba, arriba[1:]):
        if r1 <= rho <= r0:
            return z0 + (z1 - z0) * (r0 - rho) / (r0 - r1)
    return arriba[-1][0]


def construir():
    bm = bmesh.new()
    # atributos para la pintura (se borran antes de exportar)
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv", "borde", "tono")}
    cuerpo(bm, C, M_DOMO, CUPULA, CUPULA_LADOS)
    for grados, escala in BULBOS:
        a = radians(grados)
        U = Vector((cos(a), sin(a), 0.0))
        barrido(bm, C, M_BULBO, [U * (d * escala) + Vector((0.0, 0.0, BULBO_Z)) for d, _ in BULBO],
                [r * escala for _, r in BULBO], BULBO_LADOS)
    sector = 2 * pi / ROSETA
    lado = [(s_, ROSETA_ANCHO * sin(pi * s_ ** ROSETA_PANZA) ** 0.6 * sector) for s_ in ROSETA_PASOS]
    gota = [(s_, w) for s_, w in lado] + [(s_, -w) for s_, w in lado[-2:0:-1]]     # lazo cerrado, sin repetir
    for k in range(ROSETA):
        centro = sector * k
        lazo = []
        for s_, w in gota:
            rho = ROSETA_RADIO[0] + (ROSETA_RADIO[1] - ROSETA_RADIO[0]) * s_
            lazo.append((rho * cos(centro + w), rho * sin(centro + w), altura_cupula(rho) + ROSETA_SALE))
        cordon(bm, C, M_NERVIO, lazo, ROSETA_GROSOR, ROSETA_CARAS, Vector((0.0, 0.0, ROSETA_CENTRO_Z)))
    curva = suave(TENTACULO, TENTACULO_SUAVE)
    n = len(curva) - 1
    g0, g1 = TENTACULO_GROSOR
    grosor = [g0 + (g1 - g0) * (j / n) ** 0.8 for j in range(n + 1)]
    largo, raiz, sube = CILIO
    cilios = []                         # (base, direccion) en el primer cuadrante
    for j in range(CILIOS[0], min(CILIOS[1], n)):
        T = (curva[j + 1] - curva[j - 1]).normalized()
        L = Vector((-T.y, T.x, sube)).normalized()      # a la izquierda del avance: el lado de fuera del arco
        cilios.append((curva[j] + L * grosor[j] * 0.6, L))
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        esp = Vector((sx, sy, 1))
        barrido(bm, C, M_TENTACULO, [p * esp for p in curva], grosor, TENTACULO_LADOS)
        for base, L in cilios:
            b = base * esp
            barrido(bm, C, M_TENTACULO, [b, b + (L * esp) * largo], [raiz, raiz * 0.2], 3)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("Anemona")
    bm.to_mesh(me)
    bm.free()
    for nombre, color, metal, rugoso in (("Domo", (0.10, 0.15, 0.22), 0.0, 0.25),
                                         ("Bulbo", (0.80, 0.40, 0.03), 0.0, 0.15),
                                         ("Tentaculo", (0.55, 0.20, 0.08), 0.0, 0.35),
                                         ("Nervio", (0.60, 0.32, 0.22), 0.0, 0.30)):
        m = bpy.data.materials.new(nombre)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rugoso
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=radians(60.0))
    ob = bpy.data.objects.new("Anemona", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------- texturas
# Los colores se calibran en el BESTIARIO: el sol del juego es calido y le suma rojo a todo.
TEX_LADO = 1024
TEX_MUESTRAS = 8
TEX_MARGEN = 3
TEX_ISLA = 0.004
RELIEVE = 0.012

MEMBRANA_SOMBRA = (0.030, 0.050, 0.090)     # la membrana: gris azulado
MEMBRANA = (0.090, 0.140, 0.220)
IRISADO = (0.150, 0.090, 0.300)             # manchas violeta del irisado
IRISADO_UMBRAL = 0.62
NERVIO = (0.450, 0.200, 0.120)              # los nervios de la roseta: melocoton
NERVIO_CLARO = (0.620, 0.340, 0.220)
NERVIO_SOMBRA = (0.020, 0.025, 0.045)       # la franja pintada bajo cada cordon de la roseta
FALDA = (0.420, 0.300, 0.220)               # la falda de abajo: crema
BOCA = (0.120, 0.010, 0.050)                # la boca: granate
BOCA_BORDE = (0.400, 0.080, 0.150)
VENA_LUZ = (0.500, 0.230, 0.000)            # las venas doradas de la membrana (emiten)
VENA_ANCHO = 0.011          # medio ancho de la vena, en valor de ruido (mas = venas mas gordas)
PETALOS = 10
PETALO_RADIO = (0.120, 0.500)   # de que radio a que radio va cada petalo (en planta)
PETALO_ANCHO = 0.40         # medio ancho maximo, en fraccion de su sector (0.5 = se toca con el vecino)
PETALO_PANZA = 1.4          # > 1 lleva la panza del petalo hacia fuera (forma de gota)
NERVIO_GROSOR = 0.034       # medio grosor del nervio, en unidades del modelo (menos de ~0.012 no llega al juego)
BOCA_RADIO = (0.085, 0.140) # radio del agujero y de su borde
FALDA_Z = -0.030            # por debajo de esta altura es falda, sin roseta
AMBAR_SOMBRA = (0.100, 0.035, 0.004)        # el bulbo (emite: el color base va oscuro)
AMBAR = (0.220, 0.090, 0.010)
BULBO_LUZ = (1.000, 0.200, 0.000)           # el resplandor ambar de todo el bulbo
BULBO_LUZ_BASE = 0.26       # cuanto resplandece el bulbo fuera de venas y nucleo
BULBO_VENA = (1.000, 0.380, 0.020)          # las venas amarillas
BULBO_VENA_ANCHO = 0.016    # medio ancho de las venas del bulbo, en valor de ruido
NUCLEO_LUZ = (1.000, 0.030, 0.000)          # el nucleo rojo
NUCLEO = (0.48, 0.90)       # entre que avances del bulbo (fv) va el nucleo
NUCLEO_CARA = 0.50          # cuanto baja el nucleo por los costados del bulbo (en 1 - |nz|; mas = mas ancho)
NUCLEO_BLANCO = (1.000, 0.300, 0.020)       # el corazon del nucleo, mas claro
NUCLEO_HALO = 0.10          # cuanto resplandece el bulbo justo fuera del nucleo (el contraste que lo marca)
TALLO = 0.30                # hasta que avance (fv) es tallo: color de nervio, sin luz
PIEL = (0.420, 0.130, 0.050)                # tentaculos
PIEL_CLARA = (0.600, 0.260, 0.120)
PUNTA = (0.550, 0.170, 0.020)               # la punta, mas naranja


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

    def venas(escala, ancho):
        """Lineas finas y ramificadas: donde un ruido cruza por su valor medio."""
        return mate("LESS_THAN", mate("ABSOLUTE", mate("SUBTRACT", ruido(pos, escala, 2.0), 0.5)), ancho)

    v = atributo("fv")
    geo = N.new("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    xyz = N.new("ShaderNodeSeparateXYZ")
    L.new(pos, xyz.inputs[0])
    x, y, z = xyz.outputs
    negro = (0.0, 0.0, 0.0)
    emite, metal, rug, altura = negro, 0.0, 0.3, 0.0
    mugre = rampa(ruido(pos, 6.0, 4.0), 0.30, 0.80)
    grano = ruido(pos, 60.0, 2.0)

    if mat.name == "Domo":
        rho = mate("SQRT", mate("ADD", mate("MULTIPLY", x, x), mate("MULTIPLY", y, y)))
        ang = mate("ARCTAN2", y, x)
        # dentro de su sector, cada petalo es una gota: fi va de -0.5 a 0.5 y s de 0 (dentro) a 1 (fuera)
        fi = mate("ABSOLUTE", mate("SUBTRACT", mate("FRACT", mate("MULTIPLY_ADD", ang, PETALOS / (2 * pi), 0.5)), 0.5))
        s = mate("DIVIDE", mate("SUBTRACT", rho, PETALO_RADIO[0]), PETALO_RADIO[1] - PETALO_RADIO[0], tope=True)
        ancho = mate("MULTIPLY", mate("POWER", mate("SINE", mate("MULTIPLY", mate("POWER", s, PETALO_PANZA), pi)), 0.6),
                     PETALO_ANCHO)
        grosor = mate("DIVIDE", NERVIO_GROSOR * PETALOS / (2 * pi), mate("MAXIMUM", rho, 0.05))
        arriba = mate("GREATER_THAN", z, FALDA_Z)
        zona = y_(arriba, entre(s, 0.001, 0.999))
        nervio = y_(zona, mate("LESS_THAN", mate("ABSOLUTE", mate("SUBTRACT", fi, ancho)), grosor))
        boca = mate("LESS_THAN", rho, BOCA_RADIO[0])
        borde = y_(no(boca), mate("LESS_THAN", rho, BOCA_RADIO[1]))
        nervio = y_(o_(nervio, borde), no(boca))
        membrana = mezcla(mugre, MEMBRANA_SOMBRA, MEMBRANA)
        membrana = mezcla(mate("GREATER_THAN", ruido(pos, 15.0, 3.0), IRISADO_UMBRAL), membrana, IRISADO)
        vena = y_(venas(9.0, VENA_ANCHO), arriba, no(nervio), no(boca))
        base = mezcla(arriba, FALDA, membrana)
        base = mezcla(nervio, base, NERVIO_SOMBRA)     # bajo el cordon modelado: su sombra de contacto
        base = mezcla(borde, base, BOCA_BORDE)
        base = mezcla(boca, base, mezcla(rampa(rho, 0.02, BOCA_RADIO[0]), negro, BOCA))
        base = mezcla(vena, base, [c * 0.3 for c in VENA_LUZ])
        emite = mezcla(vena, negro, VENA_LUZ)
        rug = 0.22
        altura = mate("SUBTRACT", mate("ADD", nervio, mate("MULTIPLY", grano, 0.1)), boca)
    elif mat.name == "Bulbo":
        tallo = mate("LESS_THAN", v, TALLO)
        vena = y_(venas(11.0, BULBO_VENA_ANCHO), no(tallo))
        nxyz = N.new("ShaderNodeSeparateXYZ")
        L.new(geo.outputs["Normal"], nxyz.inputs[0])
        # mancha redonda: distancia al centro del nucleo, a lo largo (fv) y hacia los costados (la normal se tumba)
        dl = mate("DIVIDE", mate("SUBTRACT", v, (NUCLEO[0] + NUCLEO[1]) / 2), (NUCLEO[1] - NUCLEO[0]) / 2)
        dc = mate("DIVIDE", mate("SUBTRACT", 1.0, mate("ABSOLUTE", nxyz.outputs[2])), NUCLEO_CARA)
        dist = mate("SQRT", mate("ADD", mate("MULTIPLY", dl, dl), mate("MULTIPLY", dc, dc)))
        dist = mate("ADD", dist, mate("MULTIPLY", mate("SUBTRACT", ruido(pos, 9.0, 3.0), 0.5), 0.35))
        nucleo = no(rampa(dist, 0.25, 1.0))
        base = mezcla(tallo, mezcla(mugre, AMBAR_SOMBRA, AMBAR), mezcla(mugre, NERVIO, NERVIO_CLARO))
        halo = y_(rampa(nucleo, 0.02, 0.30), no(rampa(nucleo, 0.30, 0.55)))
        luz = mezcla(halo, [c * BULBO_LUZ_BASE for c in BULBO_LUZ], [c * NUCLEO_HALO for c in BULBO_LUZ])
        luz = mezcla(y_(vena, no(rampa(nucleo, 0.2, 0.5))), luz, BULBO_VENA)
        luz = mezcla(rampa(nucleo, 0.40, 0.60), luz, NUCLEO_LUZ)
        luz = mezcla(rampa(nucleo, 0.85, 1.00), luz, NUCLEO_BLANCO)
        emite = mezcla(rampa(v, TALLO - 0.08, TALLO + 0.10), negro, luz)
        rug = 0.15
        altura = vena
    elif mat.name == "Nervio":
        base = mezcla(mugre, NERVIO, NERVIO_CLARO)
        rug = 0.28
        altura = mate("MULTIPLY", grano, 0.2)
    else:   # Tentaculo y cilios
        base = mezcla(mugre, PIEL, PIEL_CLARA)
        base = mezcla(rampa(v, 0.55, 1.0), base, PUNTA)
        rug = 0.32
        altura = mate("MULTIPLY", ruido(pos, 40.0, 2.0), 0.35)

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

    final = bpy.data.materials.new("Anemona")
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
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "anemona-14-juego.glb"),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=92)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
