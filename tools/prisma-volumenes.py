"""Prisma-15: NPC mineral. Un racimo de cristales de hielo que irradian de un nucleo: un octaedro azul
oscuro con un rayo dentro, arriba y en el centro. Un cristal grande sale en diagonal y tres octaedros
satelite flotan alrededor. Construido por codigo.

Uso:
    blender --background --factory-startup --python tools/prisma-volumenes.py -- <carpeta de salida>

    SIN_TEXTURA=1   solo la forma: materiales planos y renders (rapido, para afinar la silueta)

Deja en la carpeta: prisma-15-juego.glb (el asset del cliente), texturas/, renders/, reporte.txt.

Ejes: alto en Z. Unidad = del eje del nucleo a la punta de los cuatro cristales cardinales (radio 1).
Las medidas salen de concepto/geometria.webp (vista superior).

Primitivas:
    cristal()   una aguja facetada: base estrecha, hombro ancho, punta
    octaedro()  el nucleo y los satelites
Todo va con sombreado PLANO (cada cara con su normal): es lo que lo hace leerse como cristal.
El racimo sale de un generador con semilla fija (SEMILLA): cambiarla cambia el racimo entero.
"""
import bpy
import bmesh
import os
import random
import sys
from math import cos, pi, radians, sin
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"

# ----------------------------------------------------------------- diales de forma
SEMILLA = 15
NUCLEO_POS = (0.0, 0.0, 0.170)      # centro del octaedro del nucleo
NUCLEO_FORMA = (0.270, 0.260, 0.250)    # radio del ecuador, alto de la punta de arriba, de la de abajo
# las agujas principales, en el plano: una cada 30 grados; las cuatro cardinales son las largas
PRINCIPALES = 12
PRINCIPAL_LARGA = 1.000
PRINCIPAL_CORTA = (0.700, 0.860)    # largo de las no cardinales (al azar entre los dos)
PRINCIPAL_ANCHO = (0.085, 0.110)
PRINCIPAL_ELEVA = 8.0               # grados arriba o abajo del plano, al azar
PRINCIPAL_LADOS = 6
# el cristal grande, en diagonal
GRANDE = (135.0, 20.0, 1.250, 0.175)    # acimut, elevacion, largo, ancho
GRANDE_LADOS = 6
GRANDE_PLANO = 0.72                 # cuanto se aplasta su seccion (1 = hexagono regular)
GRANDE_GIRO = 0.0                   # giro de la seccion sobre su eje (radianes): cual de sus caras mira arriba
GRANDE_FUSTE = (0.10, 0.78)         # entre que fracciones del largo va el fuste, de ancho constante
GRANDE_BASE = 0.70                  # ancho de la base, en fraccion del fuste
GRANDE_CINCEL = (0.06, 0.55)        # la punta es una arista, no un punto: grosor y ancho de esa arista
# el relleno: agujas cortas por todas partes
RELLENO = 86
RELLENO_ELEVA = (-55.0, 22.0)       # de que elevacion a que elevacion (grados)
RELLENO_LARGO = (0.450, 0.880)
RELLENO_LARGO_ARRIBA = (0.380, 0.600)   # las que apuntan arriba (mas de 8 grados) van cortas: no tapan el nucleo
RELLENO_ANCHO = (0.050, 0.095)
RELLENO_LADOS = 4
# la barba: agujas que cuelgan casi rectas hacia abajo
BARBA = 6
BARBA_ELEVA = (-85.0, -62.0)
BARBA_LARGO = (0.450, 0.680)
HOMBRO = (0.40, 0.65)               # a que fraccion del largo va el hombro (lo mas ancho), al azar
HOMBRO_PRINCIPAL = (0.28, 0.45)     # el de las agujas principales y el cristal grande: mas bajo = punta mas larga
BISEL = (0.60, 0.50)                # el anillo de antes de la punta: a que fraccion del tramo final va, y su ancho
PLANO = (0.55, 0.85)                # cuanto se aplasta la seccion (1 = redonda), al azar
ARRANQUE = 0.170                    # a que distancia del centro nace cada aguja (mas = menos malla enterrada)
RAIZ = 0.30                         # ancho de la base de cada aguja, en fraccion de su hombro
# las agujas no llevan tapa en la base: nacen bajo el nucleo, que es quien tapa el centro del racimo
SATELITES = ((48.0, 1.000, 0.200), (198.0, 1.020, 0.120), (318.0, 0.990, 0.060))    # acimut, radio, altura
SATELITE_FORMA = (0.075, 0.105, 0.105)

M_CRISTAL, M_NUCLEO = range(2)


# ----------------------------------------------------------------- primitivas
def loft(bm, C, mat, anillos, tono=0.0, borde=0.0, tapa_base=True):
    """anillos: listas de (punto, fu, fv) con el mismo numero de esquinas. Cierra la punta y, si se pide, la base."""
    filas = []
    for anillo in anillos:
        fila = []
        for p, fu, fv in anillo:
            vt = bm.verts.new(p)
            vt[C["fu"]], vt[C["fv"]], vt[C["borde"]], vt[C["tono"]] = fu, fv, borde, tono
            fila.append(vt)
        filas.append(fila)
    n = len(filas[0])
    for j in range(len(filas) - 1):
        for i in range(n):
            i2 = (i + 1) % n
            bm.faces.new((filas[j][i], filas[j][i2], filas[j + 1][i2], filas[j + 1][i])).material_index = mat
    if tapa_base:
        bm.faces.new(filas[0][::-1]).material_index = mat
    bm.faces.new(filas[-1]).material_index = mat


def cristal(bm, C, mat, origen, direccion, largo, ancho, lados, hombro, plano, giro, tono, bisel=False):
    """Aguja facetada. fv = avance (0 base, 1 punta). Con bisel lleva un anillo mas antes de la punta."""
    D = Vector(direccion).normalized()
    N = Matrix.Rotation(giro, 3, D) @ D.orthogonal().normalized()
    B = D.cross(N)
    O = Vector(origen)
    tramos = [(0.0, RAIZ), (hombro, 1.0)]
    if bisel:
        tramos.append((hombro + (1.0 - hombro) * BISEL[0], BISEL[1]))
    tramos.append((1.0, 0.03))
    anillos = [[(O + D * (largo * t) + (N * cos(2 * pi * i / lados) + B * sin(2 * pi * i / lados) * plano) * (ancho * k),
                 i / lados, t) for i in range(lados)] for t, k in tramos]
    loft(bm, C, mat, anillos, tono=tono, tapa_base=False)


def prisma(bm, C, mat, origen, direccion, largo, ancho, lados, plano, giro, tono):
    """El cristal grande: fuste de ancho constante y punta en cincel (acaba en una arista)."""
    D = Vector(direccion).normalized()
    N = Matrix.Rotation(giro, 3, D) @ D.orthogonal().normalized()
    B = D.cross(N)
    O = Vector(origen)
    # (avance, escala a lo ancho, escala a lo grueso)
    tramos = [(0.0, GRANDE_BASE, GRANDE_BASE), (GRANDE_FUSTE[0], 1.0, 1.0), (GRANDE_FUSTE[1], 1.0, 1.0),
              (1.0, GRANDE_CINCEL[1], GRANDE_CINCEL[0])]
    anillos = [[(O + D * (largo * t) + (N * cos(2 * pi * i / lados) * ka + B * sin(2 * pi * i / lados) * plano * kg) * ancho,
                 i / lados, t) for i in range(lados)] for t, ka, kg in tramos]
    loft(bm, C, mat, anillos, tono=tono, tapa_base=False)


def octaedro(bm, C, mat, centro, radio, arriba, abajo, borde):
    """Cuatro esquinas en el ecuador (sobre los ejes X e Y) y dos puntas. fv = 0 en el ecuador, 1 en las puntas."""
    c = Vector(centro)

    def v(p, fv):
        vt = bm.verts.new(c + Vector(p))
        vt[C["fu"]], vt[C["fv"]], vt[C["borde"]], vt[C["tono"]] = 0.0, fv, borde, 0.0
        return vt

    eq = [v((radio * cos(pi / 2 * i), radio * sin(pi / 2 * i), 0.0), 0.0) for i in range(4)]
    cima, fondo = v((0.0, 0.0, arriba), 1.0), v((0.0, 0.0, -abajo), 1.0)
    for i in range(4):
        bm.faces.new((eq[i], eq[(i + 1) % 4], cima)).material_index = mat
        bm.faces.new((eq[(i + 1) % 4], eq[i], fondo)).material_index = mat


def construir():
    az = random.Random(SEMILLA)
    bm = bmesh.new()
    # atributos para la pintura (se borran antes de exportar)
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv", "borde", "tono")}

    def rumbo(acimut, eleva):
        a, e = radians(acimut), radians(eleva)
        return Vector((cos(a) * cos(e), sin(a) * cos(e), sin(e)))

    def aguja(acimut, eleva, largo, ancho, lados, bisel=False):
        D = rumbo(acimut, eleva)
        cristal(bm, C, M_CRISTAL, D * ARRANQUE, D, largo - ARRANQUE, ancho, lados,
                az.uniform(*(HOMBRO_PRINCIPAL if bisel else HOMBRO)),
                az.uniform(*PLANO), az.uniform(0.0, pi), az.random(), bisel)

    octaedro(bm, C, M_NUCLEO, NUCLEO_POS, NUCLEO_FORMA[0], NUCLEO_FORMA[1], NUCLEO_FORMA[2], 0.0)
    for acimut, radio, z in SATELITES:
        a = radians(acimut)
        octaedro(bm, C, M_NUCLEO, (radio * cos(a), radio * sin(a), z), *SATELITE_FORMA, 1.0)

    paso = 360.0 / PRINCIPALES
    for k in range(PRINCIPALES):
        acimut = paso * k
        cardinal = abs((acimut + 45.0) % 90.0 - 45.0) < 1.0
        if abs(acimut - GRANDE[0]) < paso * 0.6:    # ese sitio es del cristal grande
            continue
        aguja(acimut + (0.0 if cardinal else az.uniform(-7.0, 7.0)),
              0.0 if cardinal else az.uniform(-PRINCIPAL_ELEVA, PRINCIPAL_ELEVA),
              PRINCIPAL_LARGA if cardinal else az.uniform(*PRINCIPAL_CORTA),
              az.uniform(*PRINCIPAL_ANCHO), PRINCIPAL_LADOS, bisel=True)
    D = rumbo(GRANDE[0], GRANDE[1])
    az.uniform(0, 1), az.uniform(0, 1), az.uniform(0, 1)    # los tres sorteos que gastaba como aguja: el racimo no cambia
    prisma(bm, C, M_CRISTAL, D * ARRANQUE, D, GRANDE[2] - ARRANQUE, GRANDE[3], GRANDE_LADOS, GRANDE_PLANO, GRANDE_GIRO,
           az.random())
    for _ in range(RELLENO):
        eleva = az.uniform(*RELLENO_ELEVA)
        aguja(az.uniform(0.0, 360.0), eleva,
              az.uniform(*(RELLENO_LARGO_ARRIBA if eleva > 8.0 else RELLENO_LARGO)),
              az.uniform(*RELLENO_ANCHO), RELLENO_LADOS)
    for _ in range(BARBA):
        aguja(az.uniform(0.0, 360.0), az.uniform(*BARBA_ELEVA), az.uniform(*BARBA_LARGO),
              az.uniform(*RELLENO_ANCHO), RELLENO_LADOS)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("Prisma")
    bm.to_mesh(me)
    bm.free()
    for nombre, color, metal, rugoso in (("Cristal", (0.35, 0.55, 0.95), 0.3, 0.15),
                                         ("Nucleo", (0.02, 0.06, 0.50), 0.3, 0.10)):
        m = bpy.data.materials.new(nombre)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rugoso
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = False            # facetado: cada cara con su normal
    ob = bpy.data.objects.new("Prisma", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------- texturas
# Los colores se calibran en el BESTIARIO: el sol del juego es calido y le suma rojo a todo.
TEX_LADO = 1024
TEX_MUESTRAS = 8
TEX_MARGEN = 3
TEX_ISLA = 0.004
RELIEVE = 0.008

HONDO = (0.015, 0.050, 0.300)       # la base de cada aguja y las caras en sombra
AZUL = (0.090, 0.250, 0.800)
HIELO = (0.450, 0.650, 1.000)       # las caras que miran a la luz y las puntas
FACETA = (0.45, 0.35, 0.50)         # hacia donde "mira la luz" pintada: cada cara toma su tono segun su normal
FACETA_RANGO = (-0.25, 0.50)
PUNTA_CLARA = (0.60, 1.00)          # entre que avances la aguja se aclara hacia la punta
TONO_PESO = 0.35                    # cuanto cambia el tono de una aguja a otra
IRIS_A = (1.000, 0.550, 0.250)      # las vetas irisadas: naranja, verde, violeta
IRIS_B = (0.350, 1.000, 0.550)
IRIS_C = (0.750, 0.400, 1.000)
IRIS_UMBRAL = 0.66                  # mas alto = menos vetas
IRIS_PESO = 0.55
FISURA = (0.800, 0.900, 1.000)      # las fisuras blancas
FISURA_ANCHO = 0.005
FISURA_ESCALA = 3.5                 # mas alto = mas fisuras y mas cortas
CRISTAL_LUZ = (0.030, 0.200, 1.000)     # el resplandor azul del interior, en la base de cada aguja
CRISTAL_LUZ_HASTA = 0.45            # hasta que avance de la aguja llega
CRISTAL_LUZ_FUERZA = 0.55
CRISTAL_METAL = 0.30
CRISTAL_RUGOSO = 0.14
NUCLEO_HONDO = (0.004, 0.012, 0.140)
NUCLEO = (0.015, 0.070, 0.550)
NUCLEO_BRILLO = (0.020, 0.100, 0.900)   # lo que emite el nucleo entero, tenue
NUCLEO_BRILLO_FUERZA = 0.25
RAYO = (0.200, 0.700, 1.000)        # el rayo cian
RAYO_CENTRO = (0.750, 0.950, 1.000)
RAYO_ANCHO = 0.014                  # medio ancho del rayo, en unidades del modelo
RAYO_TUERCE = 0.060                 # cuanto zigzaguea
RAYO_HALO = 0.110                   # radio del resplandor del cruce
SATELITE_HIELO = (0.550, 0.720, 1.000)
SATELITE_AZUL = (0.020, 0.120, 0.800)
SATELITE_CORTE = (0.38, 0.52)       # entre que fv pasa de azul (ecuador) a hielo (puntas)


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

    def o_(*fs):
        r = fs[0]
        for f in fs[1:]:
            r = mate("MAXIMUM", r, f)
        return r

    def no(f):
        return mate("SUBTRACT", 1.0, f)

    def separa(vector):
        n = N.new("ShaderNodeSeparateXYZ")
        L.new(vector, n.inputs[0])
        return n.outputs

    v = atributo("fv")
    geo = N.new("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    x, y, z = separa(pos)
    nx, ny, nz = separa(geo.outputs["True Normal"])
    negro = (0.0, 0.0, 0.0)
    # cada cara toma su tono segun hacia donde mira: es lo que separa una faceta de la de al lado
    faceta = rampa(mate("ADD", mate("ADD", mate("MULTIPLY", nx, FACETA[0]), mate("MULTIPLY", ny, FACETA[1])),
                        mate("MULTIPLY", nz, FACETA[2])), FACETA_RANGO[0], FACETA_RANGO[1])
    fisura = mate("LESS_THAN", mate("ABSOLUTE", mate("SUBTRACT", ruido(pos, FISURA_ESCALA, 1.0), 0.5)), FISURA_ANCHO)

    if mat.name == "Cristal":
        tono = mate("MULTIPLY", mate("SUBTRACT", atributo("tono"), 0.5), TONO_PESO)
        claro = mate("ADD", mate("MAXIMUM", faceta, rampa(v, PUNTA_CLARA[0], PUNTA_CLARA[1])), tono, tope=True)
        base = mezcla(rampa(claro, 0.0, 0.5), HONDO, AZUL)
        base = mezcla(rampa(claro, 0.45, 1.0), base, HIELO)
        veta = y_(mate("GREATER_THAN", ruido(pos, 5.0, 2.0), IRIS_UMBRAL), IRIS_PESO)
        color = ruido(pos, 2.5, 1.0)
        iris = mezcla(rampa(color, 0.35, 0.50), IRIS_A, IRIS_B)
        iris = mezcla(rampa(color, 0.50, 0.65), iris, IRIS_C)
        base = mezcla(veta, base, iris)
        base = mezcla(fisura, base, FISURA)
        dentro = mate("MULTIPLY", no(rampa(v, 0.0, CRISTAL_LUZ_HASTA)), CRISTAL_LUZ_FUERZA)
        emite = mezcla(dentro, negro, CRISTAL_LUZ)
        base = mezcla(mate("MULTIPLY", dentro, 0.8), base, HONDO)     # oscuro donde emite
        metal, rug = CRISTAL_METAL, CRISTAL_RUGOSO
        altura = fisura
    else:   # Nucleo y satelites (borde = 1)
        satelite = mate("GREATER_THAN", atributo("borde"), 0.5)
        # el rayo: dos trazos que se cruzan sobre la punta del nucleo, torcidos por un ruido
        tuerce = mate("MULTIPLY", mate("SUBTRACT", ruido(pos, 14.0, 3.0), 0.5), RAYO_TUERCE)
        t1 = mate("ABSOLUTE", mate("ADD", mate("SUBTRACT", y, mate("MULTIPLY", x, 0.45)), tuerce))
        t2 = mate("ABSOLUTE", mate("ADD", mate("ADD", x, mate("MULTIPLY", y, 0.30)), tuerce))
        rho = mate("SQRT", mate("ADD", mate("MULTIPLY", x, x), mate("MULTIPLY", y, y)))
        ancho = mate("MULTIPLY", RAYO_ANCHO, no(mate("MULTIPLY", rampa(rho, 0.0, NUCLEO_FORMA[0]), 0.7)))
        rayo = y_(o_(mate("LESS_THAN", t1, ancho), mate("LESS_THAN", mate("MULTIPLY", t2, 1.6), ancho)), no(satelite),
                  mate("GREATER_THAN", z, NUCLEO_POS[2]))
        halo = y_(no(rampa(rho, 0.0, RAYO_HALO)), no(satelite), mate("GREATER_THAN", z, NUCLEO_POS[2]))
        cuerpo = mezcla(faceta, NUCLEO_HONDO, NUCLEO)
        sat = mezcla(rampa(v, SATELITE_CORTE[0], SATELITE_CORTE[1]), SATELITE_AZUL, mezcla(faceta, AZUL, SATELITE_HIELO))
        base = mezcla(satelite, cuerpo, sat)
        base = mezcla(o_(rayo, halo), base, NUCLEO_HONDO)
        luz = mezcla(satelite, [c * NUCLEO_BRILLO_FUERZA for c in NUCLEO_BRILLO],
                     mezcla(rampa(v, SATELITE_CORTE[0], SATELITE_CORTE[1]), [c * 0.6 for c in NUCLEO_BRILLO], negro))
        luz = mezcla(halo, luz, RAYO)
        luz = mezcla(rayo, luz, RAYO_CENTRO)
        emite = luz
        metal, rug = 0.30, 0.10
        altura = mate("MULTIPLY", fisura, 0.5)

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

    final = bpy.data.materials.new("Prisma")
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
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "prisma-15-juego.glb"),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=92)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
