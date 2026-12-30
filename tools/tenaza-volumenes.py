"""Tenaza-11: NPC mecanico bilateral (dos pinzas a proa, casco con seis modulos blindados de nucleo
en rombo, canal de luz central y bloque de motores a popa), construido por codigo.

Uso:
    blender --background --factory-startup --python tools/tenaza-volumenes.py -- <carpeta de salida>

    SIN_TEXTURA=1   solo la forma: materiales planos y renders (rapido, para afinar la silueta)

Deja en la carpeta: tenaza-11-juego.glb (el asset del cliente), texturas/, renders/, reporte.txt.

Ejes (contrato de normalize-model.py): pinzas hacia +Y, alto en Z, simetria en X. Unidad = medio largo
(de la punta de las pinzas, y = +1, a las toberas, y = -1). Las medidas salen de concepto/geometria.webp.

Es de superficie dura y todo sale de UN contorno, el octagono (un rectangulo con las esquinas en chaflan):
    bloque()  octagonos horizontales apilados: modulos, aletas, hombros, canal, motores
    viga()    octagonos verticales barridos a lo largo de Y: el casco y las dos pinzas
"""
import bpy
import bmesh
import os
import sys
from math import cos, pi, radians, sin, sqrt
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"

# ----------------------------------------------------------------- diales de forma
# viga: secciones (y, centro en x, medio ancho, z de abajo, z de arriba, chaflan)
CASCO = [(0.36, 0.0, 0.385, -0.090, 0.080, 0.055), (-0.78, 0.0, 0.405, -0.095, 0.085, 0.055),
         (-0.90, 0.0, 0.350, -0.085, 0.075, 0.050)]
# la pinza lleva un ESCALON: entre y = 0.60 y 0.62 pierde ancho por fuera de golpe
PINZA = [(0.34, 0.255, 0.150, -0.085, 0.075, 0.045), (0.60, 0.255, 0.145, -0.080, 0.066, 0.042),
         (0.62, 0.235, 0.115, -0.072, 0.054, 0.038), (0.88, 0.215, 0.075, -0.055, 0.032, 0.028),
         (1.00, 0.195, 0.012, -0.022, -0.002, 0.004)]
PINZA_PLACA = [(0.055, 0.135, 0.035, -0.040), (0.055, 0.135, 0.035, 0.088), (0.034, 0.105, 0.024, 0.108)]
PINZA_PLACA_POS = (0.362, 0.475)    # la placa de blindaje sobre el canto de fuera, hasta el escalon
# bloque: niveles (medio ancho, medio largo, chaflan, z) de abajo arriba
MODULO = [(0.148, 0.165, 0.045, 0.060), (0.148, 0.165, 0.045, 0.150), (0.116, 0.133, 0.036, 0.205)]
MODULO_X = 0.207                    # distancia de cada fila de modulos al eje
MODULO_Y = (0.035, -0.315, -0.665)  # los tres de cada lado
HOMBRO = [(0.150, 0.075, 0.040, 0.020), (0.150, 0.075, 0.040, 0.115), (0.120, 0.050, 0.030, 0.145)]
HOMBRO_POS = (0.245, 0.335)         # donde la pinza entra en el casco
ALETA = [(0.055, 0.150, 0.035, -0.078), (0.055, 0.150, 0.035, 0.045), (0.032, 0.118, 0.025, 0.078)]
INCLINA = -0.9                      # placas de costado y de pinza: cuanto se van a popa al subir (y por z)
ALETA_X = 0.440
ALETA_Y = (0.120, -0.240, -0.600)
CANAL = [(0.034, 0.570, 0.010, 0.070), (0.034, 0.570, 0.010, 0.100)]     # la tira de luz
CANAL_Y = -0.235
RIEL = [(0.014, 0.585, 0.006, 0.070), (0.014, 0.585, 0.006, 0.122)]      # los dos railes que la flanquean
RIEL_X = 0.052
MOTOR = [(0.330, 0.060, 0.040, -0.080), (0.330, 0.060, 0.040, 0.095)]    # el bloque de popa
MOTOR_Y = -0.935
TOBERA = [(0.115, 0.010, 0.020, -0.050), (0.115, 0.010, 0.020, 0.040)]   # las dos bocas, de luz
TOBERA_POS = (0.185, -0.998)
REJA = [(0.085, 0.022, 0.008, 0.090), (0.085, 0.022, 0.008, 0.108)]      # las rejas de luz sobre el motor
REJA_POS = (0.200, -0.905)

M_CASCO, M_BLINDAJE, M_PLACA, M_LUZ, M_BORDE = range(5)


# ----------------------------------------------------------------- primitivas
_cuenta = [0]


def _tono():
    _cuenta[0] += 1
    return (_cuenta[0] * 0.618034) % 1.0


def octagono(a, b, c):
    """Las 8 esquinas (da, db) de un rectangulo de medio lado a x b con chaflan c."""
    return [(a - c, b), (-(a - c), b), (-a, b - c), (-a, -(b - c)), (-(a - c), -b), (a - c, -b), (a, -(b - c)), (a, b - c)]


def loft(bm, C, mat, anillos):
    """anillos: listas de (punto, fu, fv) con el mismo numero de esquinas. Cierra los dos extremos."""
    tono = _tono()
    filas = []
    for anillo in anillos:
        fila = []
        for p, fu, fv in anillo:
            vt = bm.verts.new(p)
            vt[C["fu"]], vt[C["fv"]], vt[C["borde"]], vt[C["tono"]] = fu, fv, 0.0, tono
            fila.append(vt)
        filas.append(fila)
    n = len(filas[0])
    for j in range(len(filas) - 1):
        for i in range(n):
            i2 = (i + 1) % n
            bm.faces.new((filas[j][i], filas[j][i2], filas[j + 1][i2], filas[j + 1][i])).material_index = mat
    bm.faces.new(filas[0][::-1]).material_index = mat
    bm.faces.new(filas[-1]).material_index = mat


def bloque(bm, C, mat, cx, cy, niveles, inclina=0.0):
    """Octagonos horizontales apilados. fu, fv = posicion dentro del bloque (-1..1 en su base).
    inclina: cuanto se desplaza en Y por unidad de altura (la placa sale en paralelogramo de perfil)."""
    a0, b0, z0 = niveles[0][0], niveles[0][1], niveles[0][3]
    loft(bm, C, mat, [[(Vector((cx + dx, cy + dy + inclina * (z - z0), z)), dx / a0, dy / b0)
                       for dx, dy in octagono(a, b, c)]
                      for a, b, c, z in niveles])


def viga(bm, C, mat, secciones, sx=1):
    """Octagonos verticales barridos a lo largo de Y. fu = posicion a lo ancho del LOMO (-1..1 en la cara
    de arriba), fv = avance a lo largo (0 en la primera seccion, 1 en la ultima)."""
    n = len(secciones) - 1
    loft(bm, C, mat, [[(Vector((sx * cx + dx, y, (z0 + z1) / 2 + dz)), dx / (a - c), j / n)
                       for dx, dz in octagono(a, (z1 - z0) / 2, c)]
                      for j, (y, cx, a, z0, z1, c) in enumerate(secciones)])


def construir():
    bm = bmesh.new()
    # atributos para la pintura (se borran antes de exportar). fu, fv = posicion dentro de cada bloque;
    # "borde" y "tono" no se usan aqui, se dejan para compartir el horneado con los otros scripts.
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv", "borde", "tono")}
    viga(bm, C, M_CASCO, CASCO)
    bloque(bm, C, M_LUZ, 0.0, CANAL_Y, CANAL)
    bloque(bm, C, M_BORDE, 0.0, MOTOR_Y, MOTOR)
    for sx in (1, -1):
        viga(bm, C, M_CASCO, PINZA, sx)
        bloque(bm, C, M_PLACA, sx * HOMBRO_POS[0], HOMBRO_POS[1], HOMBRO)
        bloque(bm, C, M_BORDE, sx * RIEL_X, CANAL_Y, RIEL)
        bloque(bm, C, M_LUZ, sx * TOBERA_POS[0], TOBERA_POS[1], TOBERA)
        bloque(bm, C, M_LUZ, sx * REJA_POS[0], REJA_POS[1], REJA)
        for y in MODULO_Y:
            bloque(bm, C, M_BLINDAJE, sx * MODULO_X, y, MODULO)
        for y in ALETA_Y:
            bloque(bm, C, M_PLACA, sx * ALETA_X, y, ALETA, INCLINA)
        bloque(bm, C, M_PLACA, sx * PINZA_PLACA_POS[0], PINZA_PLACA_POS[1], PINZA_PLACA, INCLINA)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("Tenaza")
    bm.to_mesh(me)
    bm.free()
    for nombre, color, metal, rugoso in (("Casco", (0.04, 0.045, 0.05), 0.3, 0.60),
                                         ("Blindaje", (0.06, 0.12, 0.035), 0.1, 0.65),
                                         ("Placa", (0.06, 0.12, 0.035), 0.1, 0.65),
                                         ("Luz", (0.45, 1.00, 0.02), 0.0, 0.30),
                                         ("Borde", (0.28, 0.27, 0.22), 0.4, 0.50)):
        m = bpy.data.materials.new(nombre)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rugoso
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=radians(25.0))
    ob = bpy.data.objects.new("Tenaza", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------- texturas
# Los colores se calibran en el BESTIARIO: el sol del juego es calido y le suma rojo a todo.
TEX_LADO = 1024
TEX_MUESTRAS = 8
TEX_MARGEN = 3
TEX_ISLA = 0.004
RELIEVE = 0.006

VERDE_SOMBRA = (0.006, 0.040, 0.004)    # el blindaje
VERDE = (0.018, 0.120, 0.008)
CANTO_SOMBRA = (0.018, 0.026, 0.016)     # los chaflanes: metal gris tostado
CANTO = (0.055, 0.072, 0.048)
PIZARRA = (0.008, 0.014, 0.022)         # el lomo del casco y de las pinzas
PIZARRA_CLARA = (0.022, 0.036, 0.052)
LUZ = (0.16, 1.00, 0.00)                # lo que emite: rombos, canal, rendijas y toberas
ROCE = 0.72                 # umbral del ruido: menos = mas pintura rozada
ROMBO = (0.36, 0.62)        # medio ancho y medio largo del nucleo, en fraccion del modulo
ROMBO_LUZ = 1.0
REBORDE = 0.66              # lomo de casco y pinzas: desde donde empieza el reborde de metal (0..1 del medio ancho)
REBORDE_PUNTA = 0.90        # y desde que avance (fv) la punta de la pinza es toda de metal
JUNTAS = 6.5                # juntas de panel por unidad a lo largo del casco y las pinzas
JUNTA_ANCHO = 0.016         # grosor de la junta, en unidades del modelo (menos de ~0.012 no llega al juego)
MARCO = (0.58, 0.66)        # la junta que enmarca el lomo de cada modulo (fraccion de su medio lado)
PLACA_JUNTA = 0.07          # medio grosor de la junta que parte en dos cada placa (fraccion de su medio largo)
JUNTA_TONO = 0.25           # cuanto queda del color en la junta
RENDIJAS = 16.0             # rendijas de luz por unidad a lo largo de los costados
RENDIJA_Z = (-0.050, -0.012)
RENDIJA_LUZ = 0.9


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

    u, v = atributo("fu"), atributo("fv")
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
    roce = mate("GREATER_THAN", ruido(pos, 26.0, 3.0), ROCE)
    verde = mezcla(mugre, VERDE_SOMBRA, VERDE)
    canto = mezcla(mate("MULTIPLY", mugre, mate("MULTIPLY_ADD", grano, 0.5, 0.5)), CANTO_SOMBRA, CANTO)
    # la cara dice que es: lomo (mira arriba), chaflan (inclinada) o costado
    lomo = mate("GREATER_THAN", nz, 0.92)
    chaflan = entre(nz, 0.25, 0.92)
    no_lomo = mate("SUBTRACT", 1.0, lomo)

    if mat.name == "Casco":
        costado = y_(mate("LESS_THAN", mate("ABSOLUTE", nz), 0.25), mate("GREATER_THAN", mate("ABSOLUTE", nx), 0.5))
        rendija = y_(costado, entre(z, RENDIJA_Z[0], RENDIJA_Z[1]), entre(y, -0.74, 0.88),
                     mate("LESS_THAN", mate("FRACT", mate("MULTIPLY", y, RENDIJAS)), 0.55))
        base = mezcla(lomo, verde, mezcla(mate("MULTIPLY_ADD", grano, 0.5, 0.25), PIZARRA, PIZARRA_CLARA))
        base = mezcla(o_(chaflan, y_(roce, no_lomo)), base, canto)
        # el lomo va HUNDIDO: reborde de metal alrededor y pizarra dentro (el hueco lo pone el relieve)
        reborde = y_(lomo, o_(mate("GREATER_THAN", mate("ABSOLUTE", u), REBORDE),
                              mate("GREATER_THAN", v, REBORDE_PUNTA)))
        base = mezcla(reborde, base, canto)
        junta = y_(mate("LESS_THAN", mate("FRACT", mate("MULTIPLY", y, JUNTAS)), JUNTA_ANCHO * JUNTAS),
                   mate("SUBTRACT", 1.0, reborde))
        base = mezcla(junta, base, [c * JUNTA_TONO for c in PIZARRA])
        base = mezcla(rendija, base, negro)                 # donde emite, el color base se apaga
        emite = mezcla(mate("MULTIPLY", rendija, RENDIJA_LUZ), negro, LUZ)
        metal = mate("MULTIPLY_ADD", chaflan, 0.3, 0.15)
        altura = mate("SUBTRACT", mate("ADD", mate("MULTIPLY", grano, 0.2), reborde), mate("ADD", rendija, junta))
    elif mat.name in ("Blindaje", "Placa"):
        au, av = mate("ABSOLUTE", u), mate("ABSOLUTE", v)
        bisel = chaflan     # el canto de metal va SOLO en las caras inclinadas; las verticales son blindaje
        base = mezcla(o_(bisel, roce), verde, canto)
        if mat.name == "Blindaje":
            d = mate("ADD", mate("DIVIDE", au, ROMBO[0]), mate("DIVIDE", av, ROMBO[1]))
            marco = y_(lomo, entre(mate("MAXIMUM", au, av), MARCO[0], MARCO[1]), mate("GREATER_THAN", d, 1.28))
            base = mezcla(marco, base, [c * JUNTA_TONO for c in VERDE_SOMBRA])
            rombo = y_(lomo, mate("LESS_THAN", d, 1.0))
            engaste = y_(lomo, entre(d, 1.0, 1.28))
            base = mezcla(engaste, base, PIZARRA)
            base = mezcla(rombo, base, [c * 0.5 for c in VERDE_SOMBRA])
            # facetas: mas luz en el centro del rombo
            emite = mezcla(mate("MULTIPLY", rombo, mate("MULTIPLY_ADD", d, -0.45 * ROMBO_LUZ, ROMBO_LUZ)), negro, LUZ)
            altura = mate("SUBTRACT", mate("MULTIPLY", grano, 0.15), mate("ADD", engaste, marco))
        else:
            junta = mate("LESS_THAN", av, PLACA_JUNTA)
            base = mezcla(junta, base, [c * JUNTA_TONO for c in VERDE_SOMBRA])
            altura = mate("SUBTRACT", 0.0, junta)
        metal = mate("MULTIPLY", bisel, 0.2)
    elif mat.name == "Luz":
        base = (0.015, 0.04, 0.002)
        emite = LUZ
        rug = 0.3
    else:   # Borde: railes y bloque de motores
        base = mezcla(lomo, canto, mezcla(mate("MULTIPLY_ADD", grano, 0.5, 0.25), PIZARRA, PIZARRA_CLARA))
        metal, rug = 0.4, 0.5
        altura = mate("MULTIPLY", grano, 0.2)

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

    final = bpy.data.materials.new("Tenaza")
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
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "tenaza-11-juego.glb"),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=92)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
