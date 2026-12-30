"""Erizo-08: NPC organico de simetria radial, construido por codigo.

Uso:
    blender --background --factory-startup --python tools/erizo-volumenes.py -- <carpeta de salida>

    SIN_TEXTURA=1   solo la forma: materiales planos y renders (rapido, para afinar la silueta)

Deja en la carpeta: erizo-08-juego.glb (el asset del cliente), texturas/, renders/, reporte.txt.

Ejes: plano en XY, alto en Z (en Godot queda plano en XZ). Unidad = el radio de las espinas largas.
Las medidas salen de la lamina de geometria (concepto/geometria.webp).

La forma NO esta esculpida: es una superficie en coordenadas polares. Cada rayo que sale del
centro llega hasta el contorno de la estrella, rho(angulo), y el alto a lo largo del rayo es un
perfil central (cupula + cresta de la espina) que cae a cero en el contorno.
"""
import bpy
import bmesh
import os
import sys
from math import atan2, cos, pi, radians, sin, sqrt
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"

# ----------------------------------------------------------------- diales de forma
ESPINAS = 8                 # alternan larga / corta
LARGO = (1.00, 0.81)        # radio de la punta: espina larga, espina corta
CUERPO = 0.47               # radio del cuerpo (donde nacen los valles entre espinas)
ESPINA_AFILADO = 2.5        # mas = espinas mas finas (el contorno cae antes hacia el valle)
ESPINA_GIRO = 26.0          # grados que se curva la punta, en hoz (0 = rectas, como la lamina de geometria)
ESPINA_CAIDA = 0.05         # lo que baja la punta bajo el plano (la vista lateral de la lamina)
CRESTA_FILO = 0.9           # perfil a traves de la espina: <1 = cresta en arista, 2.5 = lomo redondo
SECTOR = 12                 # segmentos por espina alrededor
ANILLOS = 16                # anillos del centro al contorno

ALTO_CUPULA = 0.10          # lo que la cupula del cuerpo sube sobre la cresta
ALTO_CRESTA = 0.10          # alto de la cresta de la espina donde nace
CRESTA_EXP = 1.4            # como cae la cresta hacia la punta
BORDE_EXP = 2.5             # redondez del perfil al llegar al contorno
VIENTRE = 0.17              # profundidad del apice de abajo
VIENTRE_LOBULOS = 0.07      # ondulacion de las costillas de abajo (16 lobulos)

OJO_RADIO = 0.20
OJO_Z = 0.11                # centro de la esfera: asoma 0,31 sobre el plano

# anillos de petalos del caparazon: (cuantos, radio donde nace, radio donde acaba, grados que barre,
#                                    medio ancho, alzado del borde de fuera, desfase en grados)
PETALOS = [
    (6, 0.205, 0.345, 118.0, 0.070, 0.085, 0.0),
    (8, 0.30, 0.42, 92.0, 0.070, 0.070, 20.0),
]
PETALO_U, PETALO_V = 30, 4
PETALO_FESTONES = 3         # arcos del borde de fuera; las puntas caen entre arco y arco (ala de murcielago)
FESTON = 0.50               # cuanto muerde cada arco, en fraccion del medio ancho
PETALO_APOYO = 0.66         # radio hasta donde llega la cupula en la que apoyan los petalos


# ----------------------------------------------------------------- la superficie
def contorno(th):
    """Radio del contorno de la estrella en el angulo th."""
    k = th / (2 * pi / ESPINAS)
    i = round(k)
    d = min(1.0, abs(k - i) * 2.0)          # 0 en el eje de la espina, 1 en el valle
    return CUERPO + (LARGO[i % 2] - CUERPO) * (1.0 - d) ** ESPINA_AFILADO


def central(s):
    """Alto de la superficie de arriba sobre el eje de una espina larga, a radio s."""
    if s < CUERPO:
        return ALTO_CRESTA + ALTO_CUPULA * (1.0 - (s / CUERPO) ** 2)
    return ALTO_CRESTA * max(0.0, 1.0 - (s - CUERPO) / (1.0 - CUERPO)) ** CRESTA_EXP


def fuera(s):
    """0 en el cuerpo, 1 en la punta de una espina larga."""
    return max(0.0, min(1.0, (s - CUERPO) / (1.0 - CUERPO)))


def z_arriba(s, th):
    t = min(1.0, s / contorno(th))
    e = BORDE_EXP + (CRESTA_FILO - BORDE_EXP) * min(1.0, fuera(s) * 3.0)
    return central(s) * (1.0 - t ** e) ** 0.6


def cupula(s):
    """La cupula del cuerpo SIN la estrella: donde apoyan los petalos. Con z_arriba se caian
    a cero en los valles entre espinas y el caparazon salia dentado."""
    return central(s) * (1.0 - min(1.0, s / PETALO_APOYO) ** BORDE_EXP) ** 0.6


def z_abajo(s, th):
    t = min(1.0, s / contorno(th))
    lob = 1.0 + VIENTRE_LOBULOS * cos(2 * ESPINAS * th)
    return -VIENTRE * (1.0 - min(1.0, s)) ** 0.9 * lob * (1.0 - t ** BORDE_EXP) ** 0.6


def punto(s, th, z):
    # la punta de la espina se curva: el angulo avanza con el cuadrado de lo que sobresale del cuerpo
    f = fuera(s)
    giro = radians(ESPINA_GIRO) * f * f
    return Vector((s * cos(th + giro), s * sin(th + giro), z - ESPINA_CAIDA * f * f))


def construir_cuerpo(bm, borde):
    n = ESPINAS * SECTOR
    arriba = bm.verts.new((0, 0, z_arriba(0.0, 0.0)))
    abajo = bm.verts.new((0, 0, z_abajo(0.0, 0.0)))
    filas_a, filas_b = [], []
    for j in range(1, ANILLOS + 1):
        t = (j / ANILLOS) ** 0.85
        fa, fb = [], []
        for i in range(n):
            th = 2 * pi * i / n
            s = t * contorno(th)
            if j == ANILLOS:                   # el contorno: arriba y abajo comparten vertice
                v = bm.verts.new(punto(s, th, 0.0))
                v[borde] = 1.0
                fa.append(v)
                fb.append(v)
            else:
                fa.append(bm.verts.new(punto(s, th, z_arriba(s, th))))
                fb.append(bm.verts.new(punto(s, th, z_abajo(s, th))))
        filas_a.append(fa)
        filas_b.append(fb)
    for i in range(n):
        i2 = (i + 1) % n
        bm.faces.new((arriba, filas_a[0][i], filas_a[0][i2])).material_index = 0
        bm.faces.new((abajo, filas_b[0][i2], filas_b[0][i])).material_index = 1
        for j in range(ANILLOS - 1):
            bm.faces.new((filas_a[j][i], filas_a[j + 1][i], filas_a[j + 1][i2],
                          filas_a[j][i2])).material_index = 0
            bm.faces.new((filas_b[j][i2], filas_b[j + 1][i2], filas_b[j + 1][i],
                          filas_b[j][i])).material_index = 1


def construir_petalo(bm, borde, hoja, phi0, r0, r1, barrido, ancho, alzado):
    """Una escama del caparazon: hoja que nace junto al ojo y se abre en espiral, con el borde
    de fuera levantado sobre la escama siguiente."""
    arriba, abajo = [], []
    for a in range(PETALO_U + 1):
        u = a / PETALO_U
        phi = phi0 + radians(barrido) * u
        rc = r0 + (r1 - r0) * u
        w = max(0.004, ancho * sin(pi * u) ** 0.6)
        fa, fb = [], []
        for b in range(PETALO_V + 1):
            v = -1.0 + 2.0 * b / PETALO_V
            feston = 1.0 - FESTON * abs(sin(pi * PETALO_FESTONES * u)) if v > 0 else 1.0
            r = rc + v * w * feston
            base = cupula(r)
            sube = alzado * (0.30 + 0.70 * (v + 1.0) / 2.0) * sin(pi * u) ** 0.5
            fa.append(bm.verts.new((r * cos(phi), r * sin(phi), base + sube)))
            fb.append(bm.verts.new((r * cos(phi), r * sin(phi), base - 0.012)))
            fa[-1][hoja] = (v + 1.0) / 2.0
            if b == PETALO_V:
                fa[-1][borde] = 1.0
        arriba.append(fa)
        abajo.append(fb)
    for a in range(PETALO_U):
        for b in range(PETALO_V):
            bm.faces.new((arriba[a][b], arriba[a + 1][b], arriba[a + 1][b + 1],
                          arriba[a][b + 1])).material_index = 0
        for b in (0, PETALO_V):                # los dos cantos
            q = (arriba[a][b], abajo[a][b], abajo[a + 1][b], arriba[a + 1][b])
            bm.faces.new(q if b == 0 else q[::-1]).material_index = 0
    for a, giro in ((0, 1), (PETALO_U, -1)):   # las dos puntas
        for b in range(PETALO_V):
            q = (arriba[a][b], arriba[a][b + 1], abajo[a][b + 1], abajo[a][b])
            bm.faces.new(q[::giro]).material_index = 0


def construir_ojo(bm):
    seg, lat = 20, 9
    filas = []
    for j in range(lat):
        e = radians(-15.0 + 105.0 * j / lat)       # desde un poco bajo el ecuador hasta casi el polo
        filas.append([bm.verts.new((OJO_RADIO * cos(e) * cos(2 * pi * i / seg),
                                    OJO_RADIO * cos(e) * sin(2 * pi * i / seg),
                                    OJO_Z + OJO_RADIO * sin(e))) for i in range(seg)])
    polo = bm.verts.new((0, 0, OJO_Z + OJO_RADIO))
    for i in range(seg):
        i2 = (i + 1) % seg
        for j in range(lat - 1):
            bm.faces.new((filas[j][i], filas[j][i2], filas[j + 1][i2],
                          filas[j + 1][i])).material_index = 2
        bm.faces.new((filas[-1][i], filas[-1][i2], polo)).material_index = 2


def construir():
    bm = bmesh.new()
    # "borde" marca el filo de las espinas y el canto de fuera de cada petalo: la pintura no puede
    # sacarlo de la posicion. Se borra antes de exportar.
    borde = bm.verts.layers.float.new("borde")
    # "hoja" va de 0 (lado de dentro del petalo, el que tapa el vecino) a 1 (su borde de fuera).
    # El cuerpo se queda en 0: lo que asoma entre petalos es sombra.
    hoja = bm.verts.layers.float.new("hoja")
    construir_cuerpo(bm, borde)
    for cuantos, r0, r1, barrido, ancho, alzado, desfase in PETALOS:
        for k in range(cuantos):
            construir_petalo(bm, borde, hoja, radians(desfase) + 2 * pi * k / cuantos, r0, r1, barrido, ancho, alzado)
    construir_ojo(bm)
    bm.normal_update()
    me = bpy.data.meshes.new("Erizo")
    bm.to_mesh(me)
    bm.free()
    for nombre, color, metal, rugoso in (("Piel", (0.03, 0.16, 0.19), 0.0, 0.35),
                                         ("Vientre", (0.06, 0.24, 0.26), 0.0, 0.45),
                                         ("Ojo", (0.012, 0.012, 0.07), 0.0, 0.05)):
        m = bpy.data.materials.new(nombre)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rugoso
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=radians(50.0))
    ob = bpy.data.objects.new("Erizo", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------- texturas
TEX_LADO = 1024
TEX_MUESTRAS = 8            # sin bisel ni oclusion: el horneado es casi directo
TEX_MARGEN = 3
TEX_ISLA = 0.004
RELIEVE = 0.010             # profundidad del relieve del mapa de normales

PIEL_OSCURA = (0.012, 0.070, 0.090)     # el caparazon
PIEL_CLARA = (0.085, 0.34, 0.35)        # la espina, hacia la punta (oscura: las venas son la luz)
VENA = (0.40, 0.95, 0.95)               # color de la vena sobre la piel
LUZ = (0.10, 0.85, 1.00)                # lo que emite (bioluminiscencia)
VIENTRE_COLOR = (0.035, 0.17, 0.19)
OJO_COLOR = (0.010, 0.010, 0.065)
OJO_NEBULOSA = (0.09, 0.03, 0.17)
VENAS_RAMAS = 9.0           # ramas por unidad a lo largo de la espina
VENA_ANCHO = 0.0055          # medio ancho de la vena central donde nace
CHISPAS = 24.0              # densidad de los puntos de luz del caparazon
PETALO_SOMBRA = (0.004, 0.022, 0.030)   # el petalo donde lo tapa el vecino
PETALO_LUZ = (0.045, 0.24, 0.27)        # el petalo hacia su borde de fuera
PETALO_CONTRASTE = 1.4      # >1 = la sombra ocupa mas ancho del petalo
PIEL_BORDE = (0.70, 0.97, 0.90)         # el canto palido de petalos y espinas
TRASLUZ = 0.05              # luz propia de la espina: finge la translucidez (el cliente no la tiene)
FILO_LUZ = 0.30             # cuanto emite el filo de la espina
# --- bioluminiscencia que se lee a tamano de juego. A 180 px el bicho mide ~90 px por unidad: la vena
# (0,0055 de medio ancho) y la chispa (0,0046 de radio) son de MEDIO PIXEL, y el mipmap se las come.
# Lo que se ve en el juego es el halo; la linea fina queda para la vista de cerca.
VENA_HALO = 0.050           # medio ancho del resplandor de la vena central, donde nace (unidades del modelo)
RAMA_HALO = 0.30            # ancho del resplandor de las ramas, en fraccion del hueco entre dos ramas
HALO_LUZ = 0.70             # cuanto emite el resplandor de las venas de la espina (0 = solo la linea)
CHISPA_HALO = 0.42          # radio del resplandor de cada chispa, en fraccion de su celda (la chispa es 0,11)
CHISPA_LUZ = 0.80           # cuanto emite ese resplandor
PETALO_FILO_LUZ = 0.55      # cuanto emite el canto de fuera de cada petalo: dibuja el remolino con luz
APAGAR = 0.80               # cuanto se oscurece el color base donde hay luz: si no, el sol enciende
                            # la vena con la emision a cero y el pulso no se ve
FIBRA_HOJA = 26             # fibras que recorren el caparazon en espiral (entero: cierra la vuelta sin costura)
PETALO_PASO = 0.085         # radio que gana la espiral por radian: el de los petalos (r1-r0)/barrido
PLIEGUES = 55.0             # pliegues del faldon entre espinas, paralelos al contorno
RED_CAPARAZON = 5.0         # celdas de las venas del caparazon
RED_TORCIDO = 0.22          # cuanto las deforma el ruido (0 = rectas, cristal roto)
RED = 7.0                   # celdas de la red fina de la espina (x2,6)
FIBRAS = 30.0               # vetas del caparazon por sector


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

    def puntos(vector, escala, radio):
        n = N.new("ShaderNodeTexVoronoi")
        n.feature = "F1"
        L.new(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = escala
        return mate("LESS_THAN", n.outputs["Distance"], radio)

    def rampa(v, a, b):
        n = N.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        pon(n.inputs[0], v)
        n.inputs[1].default_value, n.inputs[2].default_value = a, b
        return n.outputs[0]

    pos = N.new("ShaderNodeNewGeometry").outputs["Position"]
    xyz = N.new("ShaderNodeSeparateXYZ")
    L.new(pos, xyz.inputs[0])
    x, y, z = xyz.outputs
    s = mate("SQRT", mate("ADD", mate("MULTIPLY", x, x), mate("MULTIPLY", y, y)))
    # el angulo se DESENROSCA: la malla curva las espinas (punto()) y la pintura tiene que seguirlas
    f = mate("MULTIPLY_ADD", s, 1.0 / (1.0 - CUERPO), -CUERPO / (1.0 - CUERPO), tope=True)
    ang = mate("SUBTRACT", mate("ARCTAN2", y, x), mate("MULTIPLY", mate("MULTIPLY", f, f), radians(ESPINA_GIRO)))
    k = mate("MULTIPLY", ang, ESPINAS / (2 * pi))     # 1 por espina
    a = mate("SUBTRACT", mate("FRACT", mate("ADD", k, 0.5)), 0.5)       # 0 en el eje de la espina
    lateral = mate("MULTIPLY", mate("MULTIPLY", s, a), 2 * pi / ESPINAS)    # distancia al eje
    negro = (0.0, 0.0, 0.0)
    rug, metal, altura, emite = 0.4, 0.0, 0.0, negro

    if mat.name == "Piel":
        atr = N.new("ShaderNodeAttribute")
        atr.attribute_name = "borde"
        filo = mate("POWER", atr.outputs["Fac"], 8.0)
        punta = rampa(s, 0.40, 0.70)
        espina = rampa(s, 0.44, 0.54)                   # 0 caparazon, 1 espina
        # fibras: en espiral por el caparazon (a lo largo de cada petalo) y a lo largo de la espina
        hoja = mate("MULTIPLY_ADD", mate("SINE", mate("ADD", mate("MULTIPLY", mate(
            "SUBTRACT", mate("DIVIDE", s, PETALO_PASO), ang), float(FIBRA_HOJA)),
            mate("MULTIPLY", ruido(pos, 5.0), 5.0))), 0.5, 0.5)
        radial = ruido(vec(mate("MULTIPLY", k, FIBRAS), mate("MULTIPLY", s, 3.0), mate("MULTIPLY", z, 3.0)), 1.0)
        fibra = mate("ADD", mate("MULTIPLY", hoja, mate("SUBTRACT", 1.0, espina)), mate("MULTIPLY", radial, espina))
        # cada petalo lleva su degradado: sin el, el caparazon es de un solo tono y desde arriba
        # el remolino no se lee
        ath = N.new("ShaderNodeAttribute")
        ath.attribute_name = "hoja"
        luz_hoja = mate("POWER", ath.outputs["Fac"], PETALO_CONTRASTE)
        capa = mezcla(luz_hoja, PETALO_SOMBRA, PETALO_LUZ)
        tono = mezcla(espina, capa, mezcla(punta, PIEL_OSCURA, PIEL_CLARA))
        tono = mezcla(mate("MULTIPLY_ADD", fibra, 0.60, 0.40, tope=True), negro, tono)
        # pliegues del faldon: lineas paralelas al contorno de la estrella, entre el caparazon y el filo
        d = mate("MULTIPLY", mate("ABSOLUTE", a), 2.0)   # 0 eje de la espina, 1 valle
        par = mate("MODULO", mate("ABSOLUTE", mate("FLOOR", mate("ADD", k, 0.5))), 2.0)
        largo = mate("MULTIPLY_ADD", par, LARGO[1] - LARGO[0], LARGO[0])
        rho = mate("MULTIPLY_ADD", mate("POWER", mate("SUBTRACT", 1.0, d), ESPINA_AFILADO),
                   mate("SUBTRACT", largo, CUERPO), CUERPO)
        t = mate("DIVIDE", s, rho)
        pliegue = mate("MULTIPLY", mate("MULTIPLY_ADD", mate("SINE", mate("MULTIPLY", t, PLIEGUES)), 0.5, 0.5),
                       mate("MULTIPLY", rampa(t, 0.55, 0.85), mate("SUBTRACT", 1.0, rampa(s, 0.50, 0.66))))
        tono = mezcla(mate("MULTIPLY", pliegue, 0.65), tono, negro)
        # venas: una central por espina y ramas en espiga, las dos con un temblor organico
        temblor = mate("MULTIPLY", mate("SUBTRACT", ruido(pos, 6.0), 0.5), 0.07)
        dist = mate("ABSOLUTE", mate("ADD", lateral, temblor))
        ancho = mate("MULTIPLY", mate("SUBTRACT", 1.08, s), VENA_ANCHO)
        centro = mate("LESS_THAN", dist, ancho)
        # la fase de las ramas lleva ruido: sin el salen equidistantes, como un abeto
        espiga = mate("FRACT", mate("ADD", mate("SUBTRACT", mate("MULTIPLY", s, VENAS_RAMAS),
                                                 mate("MULTIPLY", dist, 1.6 * VENAS_RAMAS)),
                                     mate("MULTIPLY", ruido(pos, 3.0), 1.6)))
        rama = mate("MULTIPLY", mate("LESS_THAN", espiga, 0.038),
                    mate("LESS_THAN", dist, mate("MULTIPLY", mate("SUBTRACT", 1.0, s), 0.20)))
        # ramillas: una segunda espiga mas tupida, mas corta y con otra inclinacion
        espiga2 = mate("FRACT", mate("ADD", mate("SUBTRACT", mate("MULTIPLY", s, VENAS_RAMAS * 2.3),
                                                  mate("MULTIPLY", dist, 0.7 * VENAS_RAMAS)),
                                      mate("MULTIPLY", ruido(pos, 4.5), 2.4)))
        ramilla = mate("MULTIPLY", mate("LESS_THAN", espiga2, 0.05),
                       mate("LESS_THAN", dist, mate("MULTIPLY", mate("SUBTRACT", 1.0, s), 0.11)))
        vena = mate("MULTIPLY", mate("MAXIMUM", mate("MAXIMUM", centro, rama), ramilla),
                    mate("GREATER_THAN", s, 0.42))
        # venas del caparazon: celdas de Voronoi con la entrada DEFORMADA por ruido (rectas se leian
        # como cristal roto) y a trozos
        torcido = N.new("ShaderNodeVectorMath")
        torcido.operation = "ADD"
        ncol = N.new("ShaderNodeTexNoise")
        L.new(pos, ncol.inputs["Vector"])
        ncol.inputs["Scale"].default_value = 3.5
        escala = N.new("ShaderNodeVectorMath")
        escala.operation = "SCALE"
        L.new(ncol.outputs["Color"], escala.inputs[0])
        escala.inputs["Scale"].default_value = RED_TORCIDO
        L.new(pos, torcido.inputs[0])
        L.new(escala.outputs[0], torcido.inputs[1])
        celdas = N.new("ShaderNodeTexVoronoi")
        celdas.feature = "DISTANCE_TO_EDGE"
        L.new(torcido.outputs[0], celdas.inputs["Vector"])
        celdas.inputs["Scale"].default_value = RED_CAPARAZON
        vena_capa = mate("MULTIPLY", mate("MULTIPLY", mate("LESS_THAN", celdas.outputs["Distance"], 0.012),
                                          mate("GREATER_THAN", ruido(pos, 2.2), 0.56)),
                         mate("SUBTRACT", 1.0, espina))
        vena = mate("MAXIMUM", vena, vena_capa)

        def red(escala, grosor):
            n = N.new("ShaderNodeTexVoronoi")
            n.feature = "DISTANCE_TO_EDGE"
            L.new(pos, n.inputs["Vector"])
            n.inputs["Scale"].default_value = escala
            return mate("LESS_THAN", n.outputs["Distance"], grosor)

        # red fina dentro de la espina, solo de color. En el caparazon se probo una red gruesa de
        # Voronoi y se leia como cristal roto (lineas rectas): fuera
        red_fina = mate("MULTIPLY", red(RED * 2.6, 0.018), punta)
        chispa = mate("MULTIPLY", puntos(pos, CHISPAS, 0.11),
                      mate("GREATER_THAN", ruido(pos, 2.5), 0.36))
        chispa = mate("MULTIPLY", chispa, mate("SUBTRACT", 1.0, mate("MULTIPLY", punta, 0.7)))
        luz = mate("MAXIMUM", vena, chispa)
        # resplandores: la misma forma que la linea, pero ancha y suave (es lo que llega al juego)
        en_espina = rampa(s, 0.40, 0.50)
        halo_centro = mate("SUBTRACT", 1.0, rampa(mate("DIVIDE", dist, mate(
            "MULTIPLY", mate("SUBTRACT", 1.15, s), VENA_HALO)), 0.0, 1.0))
        halo_rama = mate("MULTIPLY", mate("SUBTRACT", 1.0, rampa(espiga, 0.02, RAMA_HALO)),
                         mate("SUBTRACT", 1.0, rampa(mate("DIVIDE", dist, mate(
                             "MULTIPLY", mate("SUBTRACT", 1.0, s), 0.20)), 0.6, 1.0)))
        halo = mate("MULTIPLY", mate("MAXIMUM", mate("POWER", halo_centro, 1.6),
                                     mate("MULTIPLY", halo_rama, 0.55)), en_espina)
        celda_chispa = N.new("ShaderNodeTexVoronoi")
        celda_chispa.feature = "F1"
        L.new(pos, celda_chispa.inputs["Vector"])
        celda_chispa.inputs["Scale"].default_value = CHISPAS
        halo_chispa = mate("POWER", mate("SUBTRACT", 1.0, rampa(celda_chispa.outputs["Distance"], 0.0, CHISPA_HALO)), 2.0)
        halo_chispa = mate("MULTIPLY", halo_chispa, mate("MULTIPLY", rampa(ruido(pos, 2.5), 0.30, 0.42),
                                                         mate("SUBTRACT", 1.0, mate("MULTIPLY", punta, 0.7))))
        canto = mate("MULTIPLY", filo, mate("SUBTRACT", 1.0, espina))      # el borde de fuera de los petalos
        base = mezcla(mate("MULTIPLY", red_fina, 0.22), tono, PIEL_BORDE)
        base = mezcla(mate("MULTIPLY", filo, mate("MULTIPLY_ADD", espina, 0.20, 0.65)), base, PIEL_BORDE)
        # donde hay luz, el color base se apaga: la vena la pinta la emision, no el sol
        base = mezcla(mate("MULTIPLY", mate("MAXIMUM", luz, mate("MULTIPLY", canto, PETALO_FILO_LUZ)), APAGAR),
                      base, [c * 0.5 for c in PIEL_OSCURA])
        emite = mezcla(mate("MULTIPLY", punta, TRASLUZ), negro, PIEL_CLARA)
        emite = mezcla(mate("MULTIPLY", mate("MULTIPLY", filo, espina), FILO_LUZ), emite, LUZ)
        emite = mezcla(mate("MULTIPLY", canto, PETALO_FILO_LUZ), emite, LUZ)
        emite = mezcla(mate("MULTIPLY", halo, HALO_LUZ), emite, LUZ)
        emite = mezcla(mate("MULTIPLY", halo_chispa, CHISPA_LUZ), emite, LUZ)
        emite = mezcla(luz, emite, mezcla(vena, LUZ, VENA))
        rug = mate("MULTIPLY_ADD", punta, -0.22, 0.38)
        altura = mate("ADD", mate("ADD", mate("MULTIPLY", fibra, 0.35), mate("MULTIPLY", vena, 0.8)),
                      mate("ADD", mate("MULTIPLY", pliegue, 0.9), mate("MULTIPLY", filo, 0.4)))
    elif mat.name == "Vientre":
        costilla = mate("MULTIPLY_ADD", mate("COSINE", mate("MULTIPLY", k, 2 * pi * 4.0)), 0.5, 0.5)
        tono = mezcla(rampa(s, 0.35, 0.85), VIENTRE_COLOR, [c * 0.8 for c in PIEL_CLARA])
        base = mezcla(mate("MULTIPLY_ADD", costilla, 0.55, 0.45), negro, tono)
        vena = mate("MULTIPLY", mate("LESS_THAN", mate("ABSOLUTE", lateral),
                                     mate("MULTIPLY", mate("SUBTRACT", 1.05, s), 0.008)),
                    mate("GREATER_THAN", s, 0.25))
        base = mezcla(mate("MULTIPLY", vena, 0.6), base, VENA)
        emite = mezcla(mate("MULTIPLY", vena, 0.6), negro, LUZ)
        rug = 0.45
        altura = mate("ADD", costilla, mate("MULTIPLY", vena, 0.5))
    else:   # Ojo
        nebulosa = rampa(ruido(pos, 5.0), 0.45, 0.75)
        base = mezcla(nebulosa, OJO_COLOR, OJO_NEBULOSA)
        estrella = puntos(pos, 55.0, 0.10)

        def disco(cx, cy, r):
            dx, dy = mate("SUBTRACT", x, cx), mate("SUBTRACT", y, cy)
            return mate("LESS_THAN", mate("SQRT", mate("ADD", mate("MULTIPLY", dx, dx),
                                                       mate("MULTIPLY", dy, dy))), r)

        luna = mate("MULTIPLY", disco(0.050, -0.030, 0.090),
                    mate("SUBTRACT", 1.0, disco(0.030, -0.018, 0.092)))
        base = mezcla(luna, base, (0.85, 0.88, 1.0))

        emite = mezcla(mate("MAXIMUM", mate("MULTIPLY", luna, 0.8), mate("MULTIPLY", estrella, 0.9)),
                       negro, (0.70, 0.85, 1.0))
        rug = 0.05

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
            ("base_color", "EMIT", "sRGB", (0.02, 0.08, 0.10, 1.0)),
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

    final = bpy.data.materials.new("Erizo")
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
            ("lateral", camara("CLat", (0, -5, 0.05), (0, 1, 0), (0, 0, 1), orto=2.3), (1000, 420))):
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
        me.attributes.remove(me.attributes["hoja"])
        me.attributes.remove(me.attributes["borde"])    # si sale como COLOR_0, Godot tine el albedo con el
        # el pivote va al centro de la caja (el giro del cliente es sobre el origen); se mueve
        # DESPUES de hornear, porque los materiales pintan por posicion
        centro = Vector([(max(v.co[i] for v in me.vertices) + min(v.co[i] for v in me.vertices)) / 2
                         for i in range(3)])
        for v in me.vertices:
            v.co -= centro
        for o in bpy.data.objects:
            o.select_set(o is ob)
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "erizo-08-juego.glb"),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=92)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
